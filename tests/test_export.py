"""Contract tests for portable tenant exports (Day 1)."""
import json
import unittest

from src.export import ExportBundle, export_tenant, verify_bundle
from src.schemas import (
    Assessment,
    AssessmentStatus,
    Candidate,
    Domain,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    Role,
    SchemaError,
    Severity,
    Span,
    Tenant,
)

T1 = "t-1"


def tenant_records():
    return [
        Tenant(id=T1, slug="acme", display_name="Acme", created_at="2026-12-25T00:00:00Z"),
        Role(id="r-1", tenant_id=T1, title="Ops Lead", domain=Domain.OPS, public_slug="ops-lead"),
        Candidate(id="c-1", tenant_id=T1, external_ref="ats:42", display_name="J Doe"),
        Assessment(
            id="a-1",
            tenant_id=T1,
            candidate_id="c-1",
            role_id="r-1",
            proposal_id="prop-1",
            status=AssessmentStatus.SUBMITTED,
            assigned_at="2026-12-24T00:00:00Z",
            due_at="2026-12-26T00:00:00Z",
        ),
        # Platform asset: no tenant_id, must not leak into the export.
        FlawedProposal(
            id="prop-1",
            library_key="freight/consolidation-memo",
            version=1,
            domain=Domain.FREIGHT,
            title="Lane consolidation memo",
            body="Body",
            flaws=(
                PlantedFlaw(
                    id="f-1",
                    kind=FlawKind.UNIT_ERROR,
                    severity=Severity.CRITICAL,
                    anchor=Span(0, 4),
                    description="d",
                    ground_truth_fix="f",
                ),
            ),
            result_tag=ResultTag.SYNTHETIC,
        ),
    ]


class TestExportContracts(unittest.TestCase):
    def test_export_is_deterministic(self):
        recs = tenant_records()
        a = export_tenant(T1, recs, "2026-12-25T12:00:00Z").to_bytes()
        # Shuffle input order: output must still be identical.
        b = export_tenant(T1, list(reversed(recs)), "2026-12-25T12:00:00Z").to_bytes()
        self.assertEqual(a, b)

    def test_export_excludes_platform_assets(self):
        bundle = export_tenant(T1, tenant_records(), "2026-12-25T12:00:00Z")
        # Tenant + Role + Candidate + Assessment; the FlawedProposal is
        # platform IP and stays out of customer exports.
        self.assertEqual(bundle.record_count(), 4)
        self.assertNotIn("FlawedProposal", bundle.manifest()["counts_by_type"])
        self.assertEqual(bundle.manifest()["counts_by_type"]["Assessment"], 1)

    def test_export_rejects_foreign_tenant_records(self):
        foreign = Candidate(id="c-9", tenant_id="t-2", external_ref="x", display_name="y")
        with self.assertRaises(SchemaError):
            export_tenant(T1, [foreign], "2026-12-25T12:00:00Z")
        foreign_tenant = Tenant(
            id="t-2", slug="other", display_name="Other", created_at="x"
        )
        with self.assertRaises(SchemaError):
            export_tenant(T1, [foreign_tenant], "2026-12-25T12:00:00Z")

    def test_bundle_checksums_verify_and_detect_tamper(self):
        bundle = export_tenant(T1, tenant_records(), "2026-12-25T12:00:00Z")
        self.assertTrue(verify_bundle(bundle))
        self.assertEqual(
            set(bundle.manifest()["checksums"]),
            {f"{type(r).__name__}:{r.id}" for r in bundle.records},
        )

    def test_from_bytes_rejects_tampered_document(self):
        bundle = export_tenant(T1, tenant_records(), "2026-12-25T12:00:00Z")
        doc = json.loads(bundle.to_bytes())
        doc["records"][0]["status"] = "expired"
        with self.assertRaises(SchemaError):
            ExportBundle.from_bytes(
                json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
            )

    def test_round_trip_preserves_records(self):
        bundle = export_tenant(T1, tenant_records(), "2026-12-25T12:00:00Z")
        restored = ExportBundle.from_bytes(bundle.to_bytes())
        self.assertEqual(restored.records, bundle.records)
        self.assertEqual(restored.manifest(), bundle.manifest())

    def test_export_is_plain_json(self):
        doc = json.loads(export_tenant(T1, tenant_records(), "x").to_bytes())
        self.assertEqual(doc["manifest"]["tenant_id"], T1)
        self.assertEqual(doc["manifest"]["format_version"], "1")
        # Tenant records carry their identity in "id"; everything else
        # must be scoped to the exported tenant.
        self.assertTrue(
            all(r.get("tenant_id", r["id"]) == T1 for r in doc["records"])
        )


if __name__ == "__main__":
    unittest.main()
