"""Parity contract: db/schema.sql columns vs src/schemas.py fields (M2->M3)."""
import re
import unittest
from pathlib import Path

import ee.calibration as calibration_mod
import src.audit as audit_mod
import src.schemas as schema_mod
import srv.auth as auth_mod
import srv.candidate as candidate_mod
import srv.feedback as feedback_mod
import srv.users as users_mod
from src.schemas import field_names

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = REPO_ROOT / "db" / "schema.sql"

# record type -> (table, extra non-field columns, field->column renames)
TABLE_MAP: dict[str, tuple[str, set[str], dict[str, str]]] = {
    "Tenant": ("tenants", set(), {}),
    "Role": ("roles", set(), {}),
    "Candidate": ("candidates", set(), {}),
    "FlawedProposal": ("flawed_proposals", set(), {}),
    "PlantedFlaw": ("planted_flaws", {"proposal_id", "ordinal"}, {}),
    "Assessment": ("assessments", set(), {}),
    "Submission": ("submissions", set(), {}),
    "Edit": (
        "edits",
        {"submission_id", "ordinal"},
        {"before": "before_text", "after": "after_text"},
    ),
    "Comment": ("comments", {"submission_id", "ordinal"}, {}),
    "TelemetryEvent": ("telemetry_events", {"submission_id", "ordinal"}, {}),
    "ScoreReport": ("score_reports", set(), {}),
    "RubricScore": ("rubric_scores", {"report_id", "ordinal"}, {}),
    "AuditEvent": ("audit_events", set(), {}),
    # ee-layer record: tenant_id derived from the assessment at write
    "Outcome": ("outcomes", {"tenant_id"}, {}),
    # service-layer record: credentials, tenant_id NULL for platform
    "ApiKey": ("api_keys", set(), {}),
    # service-layer record: one invite credential per assessment
    "CandidateToken": ("candidate_tokens", set(), {}),
    # service-layer record: open feedback intake (tenant_id "" = anon)
    "Feedback": ("feedback", set(), {}),
    # service-layer records: recruiter identity + rls_ login sessions
    "User": ("users", set(), {}),
    "Session": ("user_sessions", set(), {}),
}

# fields serialized into child tables / split into column pairs
SCALAR_ONLY: dict[str, set[str]] = {
    "FlawedProposal": {"flaws"},
    "Submission": {"edits", "comments", "telemetry"},
    "ScoreReport": {"scores"},
}
SPAN_FIELDS = {"anchor"}  # -> anchor_start / anchor_end


def table_columns(sql: str) -> dict[str, set[str]]:
    tables: dict[str, set[str]] = {}
    for m in re.finditer(
        r"CREATE TABLE(?: IF NOT EXISTS)? (\w+)\s*\((.*?)\);", sql, re.DOTALL
    ):
        name, body = m.group(1), m.group(2)
        cols = set()
        for line in body.splitlines():
            line = line.strip().rstrip(",")
            if not line or line.upper().startswith(
                ("PRIMARY KEY", "UNIQUE", "CHECK", "FOREIGN KEY")
            ):
                continue
            cols.add(line.split()[0])
        tables[name] = cols
    return tables


class TestSchemaParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = table_columns(SCHEMA_SQL.read_text())

    def test_every_mapped_table_exists(self):
        for table, _, _ in TABLE_MAP.values():
            with self.subTest(table=table):
                self.assertIn(table, self.tables)

    def test_columns_cover_record_fields(self):
        types = {
            n: getattr(schema_mod, n)
            for n in TABLE_MAP
            if hasattr(schema_mod, n)
        }
        types["AuditEvent"] = audit_mod.AuditEvent
        types["Outcome"] = calibration_mod.Outcome
        types["ApiKey"] = auth_mod.ApiKey
        types["CandidateToken"] = candidate_mod.CandidateToken
        types["Feedback"] = feedback_mod.Feedback
        types["User"] = users_mod.User
        types["Session"] = users_mod.Session
        for rec_name, (table, extras, renames) in TABLE_MAP.items():
            cols = self.tables[table]
            expected_cols = set(extras)
            for fname in field_names(types[rec_name]):
                if fname in SCALAR_ONLY.get(rec_name, set()):
                    continue
                if fname in SPAN_FIELDS:
                    expected_cols |= {"anchor_start", "anchor_end"}
                else:
                    expected_cols.add(renames.get(fname, fname))
            with self.subTest(table=table):
                self.assertEqual(
                    expected_cols - cols,
                    set(),
                    f"{table} missing columns: {expected_cols - cols}",
                )

    def test_no_orphan_tables(self):
        mapped = {t for t, _, _ in TABLE_MAP.values()}
        self.assertEqual(set(self.tables) - mapped, set())

    def test_audit_chain_columns_present(self):
        cols = self.tables["audit_events"]
        self.assertTrue({"seq", "prev_digest", "digest"} <= cols)

    def test_tenant_scoped_tables_have_tenant_index(self):
        sql = SCHEMA_SQL.read_text()
        for table in (
            "roles", "candidates", "assessments",
            "submissions", "score_reports", "audit_events", "outcomes",
        ):
            with self.subTest(table=table):
                self.assertIn(f"{table}_tenant_idx", sql)

    def test_flawed_proposals_have_no_tenant_column(self):
        # platform asset must not be tenant-scoped
        self.assertNotIn("tenant_id", self.tables["flawed_proposals"])


if __name__ == "__main__":
    unittest.main()
