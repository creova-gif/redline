"""End-to-end verification for redline (Day 5).

One run through the entire product loop: enterprise license → verified
pack install → assign → submit → deterministic score → portable export
→ audit verification → ATS calibration → training-gate enforcement.
"""
import unittest

from ee.calibration import Decision, Outcome, calibrate
from ee.license import Feature, Tier, issue_license, require_feature, verify_license
from ee.packs import DomainPack, install_pack
from ee.training import DataReuseError, TrainingConsent, assert_training_permitted
from src.engine import Engine
from src.export import ExportBundle, export_tenant
from src.schemas import (
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    RubricDimension,
    Severity,
    Span,
    Tenant,
)

SECRET = "e2e-vendor-secret"
T0 = "2026-12-25T09:00:00Z"


def verified_pack() -> DomainPack:
    body = (
        "PR description: migrate reporting tables to nightly batch. "
        "Cutover assumes zero in-flight writes during the 2AM window."
    )
    return DomainPack(
        key="ee/ops-verified-e2e",
        domain="ops",
        verified_by="domain-review@redline",
        evidence="reviewed-against-production-incident-logs",
        proposals=(
            FlawedProposal(
                id="e2e-prop-1",
                library_key="ee/ops-batch-migration-pr",
                version=1,
                domain=Domain.OPS,
                title="Reporting batch migration",
                body=body,
                flaws=(
                    PlantedFlaw(
                        id="f1",
                        kind=FlawKind.UNSAFE_ASSUMPTION,
                        severity=Severity.CRITICAL,
                        anchor=Span(body.find("zero in-flight"), body.find("zero in-flight") + 14),
                        description="In-flight writes exist 24/7; zero-write window is false.",
                        ground_truth_fix="Use dual-write + backfill reconciliation.",
                    ),
                ),
            ),
        ),
    )


class TestEndToEnd(unittest.TestCase):
    def test_full_product_loop(self):
        # 1. enterprise license verified offline
        token = issue_license(
            licensee="acme", tier=Tier.ENTERPRISE,
            issued_at="2026-12-01T00:00:00Z",
            expires_at="2027-12-01T00:00:00Z", secret=SECRET,
        )
        lic = verify_license(token, SECRET, now=T0)
        require_feature(lic, Feature.DOMAIN_VERIFIED_PACKS)

        # 2. verified pack installs into a fresh engine
        engine = Engine()
        install_pack(engine, verified_pack(), lic, at=T0, actor="ops")

        # 3. candidate assigned, submits a questioning+fixing edit
        a = engine.assign(
            tenant_id="t-1", candidate_id="c-1", role_id="r-1",
            proposal_id="e2e-prop-1", assigned_at=T0,
            due_at="2026-12-26T09:00:00Z", actor="recruiter",
        )
        flaw = verified_pack().proposals[0].flaws[0]
        engine.submit(
            a.id,
            comments=(Comment(anchor=flaw.anchor, text="in-flight writes", at="2026-12-25T10:00:00Z"),),
            edits=(Edit(kind=EditKind.REPLACE, anchor=flaw.anchor,
                        before="zero in-flight", after="dual-write window",
                        at="2026-12-25T10:05:00Z"),),
            submitted_at="2026-12-25T10:10:00Z", actor="candidate",
        )

        # 4. deterministic score lands
        report = engine.score(
            a.id, rubric_version="rubric-1.0", created_at="2026-12-25T12:00:00Z",
            actor="scorer", result_tag=ResultTag.PILOT,
        )
        scores = {s.dimension: s.score for s in report.scores}
        self.assertEqual(scores[RubricDimension.QUESTIONED], 1.0)
        self.assertEqual(scores[RubricDimension.FIXED], 1.0)

        # 5. portable tenant export round-trips with checksums intact
        tenant = Tenant(id="t-1", slug="acme", display_name="Acme", created_at=T0)
        bundle = export_tenant(
            "t-1",
            [tenant]
            + list(engine.assessments.values())
            + list(engine.submissions.values())
            + [report],
            "2026-12-25T13:00:00Z",
        )
        restored = ExportBundle.from_bytes(bundle.to_bytes())
        self.assertEqual(restored.records, bundle.records)

        # 6. audit chain is intact and covers every transition
        self.assertTrue(engine.audit.verify())
        actions = [e.action for e in engine.audit]
        self.assertEqual(
            actions,
            [
                "proposal.registered",
                "ee.pack.installed",
                "assessment.assigned",
                "submission.received",
                "assessment.scored",
            ],
        )

        # 7. ATS calibration consumes pilot-tagged outcomes
        cal = calibrate(
            [report],
            [Outcome(assessment_id=a.id, decision=Decision.HIRED, at="2026-12-26T09:00:00Z")],
            lic,
            result_tag=ResultTag.PILOT,
        )
        self.assertEqual(cal.n_matched, 1)
        self.assertEqual(cal.threshold_accuracy, 1.0)

        # 8. pilot-tagged data can't train without consent
        with self.assertRaises(DataReuseError):
            assert_training_permitted(report)
        assert_training_permitted(
            report,
            TrainingConsent(tenant_id="t-1", granted=True,
                            scope="rubric-eval", recorded_at=T0),
        )


if __name__ == "__main__":
    unittest.main()
