"""Live-Postgres integration test for the service layer (M2->M3).

Gated on ``REDLINE_TEST_DSN`` — runs in CI against a postgres:16
service container and locally against ``docker compose up -d db``:

    export REDLINE_TEST_DSN=postgresql://redline:redline@localhost:5432/redline

Unlike tests/test_pgstore.py (SQL shape via a fake conn), this runs the
real driver end-to-end: applies schema+seed DDL, drives the API over
HTTP, then re-reads persisted rows — including a full re-verification
of the hash-chained audit trail as stored.
"""
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")  # driver gate

from src.audit import AuditEvent, AuditLog
from srv.api import create_server
from srv.pgstore import PostgresStore

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = (REPO_ROOT / "db" / "schema.sql").read_text()
SEED_SQL = (REPO_ROOT / "db" / "seed_demo.sql").read_text()
PROPOSAL_DOC = json.loads(
    (REPO_ROOT / "web" / "public" / "proposal.fixture.json").read_text()
)
SUBMISSION_DOC = json.loads(
    (REPO_ROOT / "web" / "test" / "fixture.submission.json").read_text()
)

DSN = os.environ.get("REDLINE_TEST_DSN")
pytestmark = pytest.mark.skipif(
    not DSN, reason="REDLINE_TEST_DSN not set — no live Postgres"
)


# demo keys provisioned by db/seed_demo.sql (DEV-only documented keys)
TENANT_KEY = "rlk_demo_tenant_dev_only"
PLATFORM_KEY = "rlk_demo_platform_dev_only"


def _req(base: str, method: str, path: str, body=None,
         key: str = TENANT_KEY):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-Api-Key"] = key
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _count(conn, table: str) -> int:
    return int(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0])


@unittest.skipIf(not DSN, "no live Postgres")
class TestLivePostgres(unittest.TestCase):
    """One live server + one fresh DB per run; TRUNCATE makes it rerunnable."""

    conn = None
    httpd = None
    thread = None
    base = ""

    @classmethod
    def setUpClass(cls):
        cls.conn = psycopg.connect(DSN, autocommit=True)
        store = PostgresStore(cls.conn)
        store.apply_schema(SCHEMA_SQL)
        cls.conn.execute(SEED_SQL)
        for t in ("tenants", "flawed_proposals", "audit_events"):
            cls.conn.execute(f"TRUNCATE {t} CASCADE")
        cls.conn.execute(SEED_SQL)
        cls.httpd = create_server(store, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        cls.conn.close()

    def test_full_loop_persists_and_audit_verifies(self):
        status, d = _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        self.assertEqual(status, 201, d)
        status, d = _req(
            self.base,
            "POST",
            "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "demo-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": "2026-12-25T09:00:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
        )
        self.assertEqual(status, 201, d)
        aid = d["id"]
        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, report = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 201, report)

        c = self.conn
        for table, want in (
            ("flawed_proposals", 1), ("planted_flaws", 1),
            ("assessments", 1), ("submissions", 1),
            ("edits", 1), ("comments", 1), ("telemetry_events", 1),
            ("score_reports", 1), ("rubric_scores", 3),
            # fk test ran first: its 2 events persist too — the chain
            # records the attempt even though the entity write 500'd
            ("audit_events", 5),
        ):
            self.assertEqual(_count(c, table), want, table)

        status_val = c.execute(
            "SELECT status FROM assessments WHERE id = %s", (aid,)
        ).fetchone()[0]
        self.assertEqual(status_val, "scored")

        # Rebuild the stored audit chain and re-verify digests end-to-end.
        rows = c.execute(
            "SELECT seq, at, actor, action, entity_type, entity_id,"
            " tenant_id, payload, prev_digest, digest"
            " FROM audit_events ORDER BY seq"
        ).fetchall()
        events = [
            AuditEvent(
                seq=r[0], at=r[1], actor=r[2], action=r[3],
                entity_type=r[4], entity_id=r[5], tenant_id=r[6],
                payload=tuple(sorted(dict(r[7]).items())),
                prev_digest=r[8], digest=r[9],
            )
            for r in rows
        ]
        self.assertTrue(AuditLog(events).verify())

    def test_fk_violation_maps_to_500_json(self):
        status, d = _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        self.assertEqual(status, 201, d)
        status, err = _req(
            self.base,
            "POST",
            "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "ghost-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": "2026-12-25T10:00:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
        )
        # DB rejects the ghost candidate FK — must be a JSON error,
        # never a dropped connection. (A ghost *tenant* now fails
        # auth at 403 before the DB is ever reached.)
        self.assertEqual(status, 500, err)
        self.assertIn("error", err)

    def test_restart_rehydrates_engine_state(self):
        """A fresh server over the same DB must boot fully hydrated —
        the pilot case: restart mid-lifecycle, keep serving."""
        # second server process over a second store/conn
        conn2 = psycopg.connect(DSN, autocommit=True)
        store2 = PostgresStore(conn2)
        httpd2 = create_server(store2, port=0)
        base2 = f"http://127.0.0.1:{httpd2.server_address[1]}"
        t2 = threading.Thread(target=httpd2.serve_forever)
        t2.start()
        try:
            # proposals hydrated: a new assignment works without
            # re-registering the proposal through the API
            status, d = _req(
                base2,
                "POST",
                "/v1/assessments",
                {
                    "tenant_id": "demo-tenant",
                    "candidate_id": "demo-candidate",
                    "role_id": "demo-role",
                    "proposal_id": PROPOSAL_DOC["id"],
                    "assigned_at": "2026-12-25T11:00:00Z",
                    "due_at": "2026-12-25T18:00:00Z",
                },
            )
            self.assertEqual(status, 201, d)
            open_aid = d["id"]

            # reports hydrated: a previously-scored report reads back
            rid = self.conn.execute(
                "SELECT id FROM score_reports LIMIT 1"
            ).fetchone()[0]
            status, rep = _req(base2, "GET", f"/v1/reports/{rid}")
            self.assertEqual(status, 200, rep)
            self.assertEqual(rep["id"], rid)

            # lifecycle continues: submit + score against the
            # post-restart assignment
            sub = dict(SUBMISSION_DOC, assessment_id=open_aid)
            status, rep2 = _req(base2, "POST", "/v1/submissions", sub)
            self.assertEqual(status, 201, rep2)

            # audit continues the same persisted chain (no re-genesis)
            seqs = [
                r[0]
                for r in self.conn.execute(
                    "SELECT seq FROM audit_events ORDER BY seq"
                ).fetchall()
            ]
            self.assertEqual(seqs, list(range(len(seqs))))
        finally:
            httpd2.shutdown()
            httpd2.server_close()
            t2.join(timeout=5)
            conn2.close()


if __name__ == "__main__":
    unittest.main()
