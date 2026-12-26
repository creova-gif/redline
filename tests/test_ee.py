"""Contract tests for the commercial /ee boundary (Day 4)."""
import unittest

from benchmarks.corpus import _flaw, proposals
from ee.calibration import Decision, Outcome, calibrate
from ee.license import (
    Feature,
    LicenseError,
    Tier,
    issue_license,
    require_feature,
    verify_license,
)
from ee.packs import DomainPack, install_pack
from ee.training import DataReuseError, TrainingConsent, assert_training_permitted
from src.engine import Engine
from src.schemas import (
    Domain,
    FlawedProposal,
    FlawKind,
    ResultTag,
    RubricDimension,
    RubricScore,
    ScoreReport,
    Severity,
)

SECRET = "unit-test-vendor-secret"
T = "2026-12-25T10:00:00Z"


def ent_license(tier: Tier = Tier.ENTERPRISE):
    return verify_license(
        issue_license(
            licensee="acme",
            tier=tier,
            issued_at="2026-12-01T00:00:00Z",
            expires_at="2027-12-01T00:00:00Z",
            secret=SECRET,
        ),
        SECRET,
        now=T,
    )


def freight_pack() -> DomainPack:
    body = (
        "Verified memo: drayage pool pricing quoted per-container. "
        "Fuel surcharge baked into linehaul at 22%."
    )
    return DomainPack(
        key="ee/freight-verified-v1",
        domain="freight",
        verified_by="domain-review@redline",
        evidence="verified-against-40-carrier-contracts",
        proposals=(
            FlawedProposal(
                id="ee-freight-1",
                library_key="ee/freight-drayage-quote",
                version=1,
                domain=Domain.FREIGHT,
                title="Drayage pool quote",
                body=body,
                flaws=(
                    _flaw(
                        "f1",
                        FlawKind.FACTUAL_ERROR,
                        Severity.CRITICAL,
                        body,
                        "22%",
                        "FSC is published separately; bundling hides the true rate.",
                        "Break out FSC as its own line item.",
                    ),
                ),
            ),
        ),
    )


class TestLicense(unittest.TestCase):
    def test_issue_verify_round_trip(self):
        lic = ent_license()
        self.assertEqual(lic.licensee, "acme")
        self.assertEqual(lic.tier, Tier.ENTERPRISE)
        self.assertTrue(lic.has(Feature.DOMAIN_VERIFIED_PACKS))
        self.assertTrue(lic.has(Feature.ATS_CALIBRATION))

    def test_tampered_and_wrong_secret_rejected(self):
        token = issue_license(
            licensee="acme", tier=Tier.ENTERPRISE,
            issued_at="x", expires_at="2999-01-01", secret=SECRET,
        )
        with self.assertRaises(LicenseError):
            verify_license(token, "other-secret", now=T)
        payload, sig = token.split(".")
        with self.assertRaises(LicenseError):
            verify_license(f"{payload[::-1]}.{sig}", SECRET, now=T)

    def test_expired_and_malformed_rejected(self):
        token = issue_license(
            licensee="acme", tier=Tier.STARTUP,
            issued_at="2020-01-01", expires_at="2021-01-01", secret=SECRET,
        )
        with self.assertRaises(LicenseError):
            verify_license(token, SECRET, now=T)
        with self.assertRaises(LicenseError):
            verify_license("not-a-token", SECRET, now=T)

    def test_feature_gating_by_tier(self):
        startup = ent_license(Tier.STARTUP)
        self.assertTrue(startup.has(Feature.PROOF_OF_WORK_PAGES))
        with self.assertRaises(LicenseError):
            require_feature(startup, Feature.DOMAIN_VERIFIED_PACKS)
        with self.assertRaises(LicenseError):
            require_feature(None, Feature.ATS_CALIBRATION)


class TestDomainPacks(unittest.TestCase):
    def test_install_requires_entitlement(self):
        engine = Engine()
        with self.assertRaises(LicenseError):
            install_pack(
                engine, freight_pack(), ent_license(Tier.STARTUP),
                at=T, actor="ops",
            )
        self.assertEqual(engine.proposals, {})

    def test_enterprise_install_registers_and_audits(self):
        engine = Engine()
        lic = ent_license()
        installed = install_pack(
            engine, freight_pack(), lic, at=T, actor="ops"
        )
        self.assertEqual(len(installed), 1)
        self.assertIn("ee-freight-1", engine.proposals)
        event = list(engine.audit)[-1]
        self.assertEqual(event.action, "ee.pack.installed")
        self.assertEqual(event.entity_id, "ee/freight-verified-v1")
        self.assertTrue(engine.audit.verify())

    def test_ee_proposals_flow_through_engine(self):
        engine = Engine()
        install_pack(engine, freight_pack(), ent_license(), at=T, actor="ops")
        a = engine.assign(
            tenant_id="t-1", candidate_id="c-1", role_id="r-1",
            proposal_id="ee-freight-1", assigned_at=T,
            due_at="2026-12-26T00:00:00Z", actor="r",
        )
        engine.submit(a.id, submitted_at=T, actor="c")
        report = engine.score(
            a.id, rubric_version="v1", created_at=T, actor="s"
        )
        self.assertEqual(report.assessment_id, a.id)


class TestCalibration(unittest.TestCase):
    def _reports(self):
        def rep(rid, aid, mean):
            dims = [RubricDimension.QUESTIONED, RubricDimension.FIXED, RubricDimension.DIRECTED_AI]
            return ScoreReport(
                id=rid, tenant_id="t-1", assessment_id=aid,
                rubric_version="v1",
                scores=tuple(RubricScore(dimension=d, score=mean) for d in dims),
                result_tag=ResultTag.PILOT, created_at=T,
            )

        return [rep("r1", "a1", 0.9), rep("r2", "a2", 0.2)]

    def test_gated_and_computes_separation(self):
        lic = ent_license()
        outcomes = (
            Outcome(assessment_id="a1", decision=Decision.HIRED, at=T),
            Outcome(assessment_id="a2", decision=Decision.REJECTED, at=T),
        )
        rep = calibrate(
            self._reports(), outcomes, lic, result_tag=ResultTag.PILOT
        )
        self.assertEqual(rep.n_matched, 2)
        self.assertEqual(rep.mean_score_hired, 0.9)
        self.assertEqual(rep.mean_score_rejected, 0.2)
        self.assertEqual(rep.threshold_accuracy, 1.0)
        with self.assertRaises(LicenseError):
            calibrate(self._reports(), outcomes, ent_license(Tier.STARTUP),
                      result_tag=ResultTag.PILOT)


class TestTrainingGate(unittest.TestCase):
    def test_synthetic_always_permitted(self):
        for p in proposals():
            assert_training_permitted(p)  # no raise

    def test_pilot_requires_scoped_consent(self):
        report = ScoreReport(
            id="r", tenant_id="t-1", assessment_id="a",
            rubric_version="v1", scores=(), result_tag=ResultTag.PILOT,
            created_at=T,
        )
        with self.assertRaises(DataReuseError):
            assert_training_permitted(report)
        with self.assertRaises(DataReuseError):  # consent scoped to other tenant
            assert_training_permitted(
                report,
                TrainingConsent(tenant_id="t-2", granted=True,
                                scope="eval", recorded_at=T),
            )
        assert_training_permitted(
            report,
            TrainingConsent(tenant_id="t-1", granted=True,
                            scope="eval", recorded_at=T),
        )


if __name__ == "__main__":
    unittest.main()
