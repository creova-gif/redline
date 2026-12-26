"""Threat-model controls enforced in code (Day 4).

Each test maps to a line in docs/THREAT_MODEL.md.
"""
import re
import unittest
from pathlib import Path

from benchmarks.corpus import proposals
from src.engine import Engine
from src.export import ExportBundle, export_tenant
from src.schemas import SchemaError, Tenant

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"

SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),                    # AWS access key
    re.compile(r"ghp_[A-Za-z0-9]{36,}"),               # GitHub PAT
    re.compile(r"sk-[A-Za-z0-9]{20,}"),                # OpenAI-style key
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),       # Slack tokens
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)password\s*[:=]\s*['\"][^'\"]{8,}"),
)


class TestLicenseBoundary(unittest.TestCase):
    def test_core_never_imports_ee(self):
        offenders = []
        for path in SRC_DIR.rglob("*.py"):
            text = path.read_text()
            if re.search(r"^\s*(from|import)\s+ee\b", text, re.MULTILINE):
                offenders.append(path.name)
        self.assertEqual(offenders, [])

    def test_no_hardcoded_secrets_in_product_code(self):
        # scans shipped code + harnesses; tests may hold fixture secrets
        hits = []
        for d in ("src", "ee", "benchmarks", "evals"):
            for path in (REPO_ROOT / d).rglob("*.py"):
                text = path.read_text()
                for pat in SECRET_PATTERNS:
                    for m in pat.finditer(text):
                        hits.append(f"{path.relative_to(REPO_ROOT)}: {m.group(0)[:12]}…")
        self.assertEqual(hits, [])


def engine_state() -> Engine:
    engine = Engine()
    engine.register_proposal(proposals()[0], at="t0", actor="s")
    for tenant, cand in (("t-1", "c-1"), ("t-2", "c-2")):
        a = engine.assign(
            tenant_id=tenant, candidate_id=cand, role_id=f"r-{tenant}",
            proposal_id=proposals()[0].id, assigned_at="t0",
            due_at="t9", actor="r",
        )
        engine.submit(a.id, submitted_at="t1", actor="c")
    return engine


class TestTenantIsolation(unittest.TestCase):
    def test_engine_records_export_without_cross_leak(self):
        engine = engine_state()
        records = list(engine.assessments.values()) + list(
            engine.submissions.values()
        )
        b1 = export_tenant(
            "t-1", [r for r in records if r.tenant_id == "t-1"], "now"
        )
        b2 = export_tenant(
            "t-2", [r for r in records if r.tenant_id == "t-2"], "now"
        )
        self.assertTrue(all(r.tenant_id == "t-1" for r in b1.records))
        self.assertTrue(all(r.tenant_id == "t-2" for r in b2.records))
        self.assertNotEqual(b1.to_bytes(), b2.to_bytes())

    def test_export_rejects_mixed_tenant_input(self):
        engine = engine_state()
        mixed = list(engine.assessments.values())
        with self.assertRaises(SchemaError):
            export_tenant("t-1", mixed, "now")


class TestPortableExports(unittest.TestCase):
    def test_engine_derived_records_round_trip(self):
        engine = engine_state()
        tenant = Tenant(id="t-1", slug="acme", display_name="Acme", created_at="t0")
        records = [tenant] + [
            r for r in engine.assessments.values() if r.tenant_id == "t-1"
        ]
        bundle = export_tenant("t-1", records, "now")
        restored = ExportBundle.from_bytes(bundle.to_bytes())
        self.assertEqual(restored.records, bundle.records)


if __name__ == "__main__":
    unittest.main()
