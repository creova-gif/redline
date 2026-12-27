"""SQL-emission tests for srv.pgstore (M2->M3).

``psycopg`` is optional: the whole module skips when the driver is not
installed (local stdlib-only runs). When installed — e.g. the Docker
verify stage — these tests pin the SQL shape against db/schema.sql
using a recording fake connection; no live server required.
"""
import unittest

import pytest

psycopg = pytest.importorskip("psycopg")  # driver gate

from ee.calibration import Decision, Outcome
from src.audit import GENESIS_DIGEST, AuditLog
from src.engine import Engine
from src.schemas import (
    Domain,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    Severity,
    Span,
)
from srv.pgstore import PostgresStore

BODY = (
    "Memo: consolidate regional freight onto carrier X. "
    "Projected savings 40% weekly. Compliance sign-off assumed."
)


def make_proposal() -> FlawedProposal:
    return FlawedProposal(
        id="prop-1",
        library_key="freight/consolidation-memo",
        version=1,
        domain=Domain.FREIGHT,
        title="Lane consolidation memo",
        body=BODY,
        flaws=(
            PlantedFlaw(
                id="flaw-1",
                kind=FlawKind.UNIT_ERROR,
                severity=Severity.CRITICAL,
                anchor=Span(69, 72),  # "40%"
                description="Savings figure uses wrong units.",
                ground_truth_fix="~8% annualized.",
            ),
        ),
    )


class FakeCursor:
    def __init__(self, conn: "FakeConn") -> None:
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        pass

    def execute(self, sql, params=None):
        self.conn.calls.append(("execute", sql, params))
        return self

    def executemany(self, sql, seq):
        rows = list(seq)
        self.conn.calls.append(("executemany", sql, rows))
        return self

    def fetchone(self):
        return (0,)


class FakeConn:
    """Duck-typed psycopg connection recording every call."""

    def __init__(self) -> None:
        self.calls: list = []

    def cursor(self):
        return FakeCursor(self)

    def execute(self, sql, params=None):
        self.calls.append(("execute", sql, params))
        return FakeCursor(self)

    def executemany(self, sql, seq):
        self.calls.append(("executemany", sql, list(seq)))
        return FakeCursor(self)


def table_of(sql: str) -> str:
    assert sql.strip().upper().startswith("INSERT INTO")
    return sql.split()[2]


class TestPostgresStore(unittest.TestCase):
    def setUp(self):
        self.conn = FakeConn()
        self.store = PostgresStore(self.conn)

    def test_put_proposal_inserts_proposal_and_flaws(self):
        prop = make_proposal()
        self.store.put_proposal(prop)
        tables = [table_of(c[1]) for c in self.conn.calls]
        self.assertEqual(tables, ["flawed_proposals", "planted_flaws"])
        flaws = self.conn.calls[1][2]
        self.assertEqual(len(flaws), len(prop.flaws))
        for row, flaw in zip(flaws, prop.flaws):
            self.assertEqual(row[0], flaw.id)
            self.assertEqual(row[1], prop.id)

    def test_put_assessment_upserts_status(self):
        engine = Engine()
        prop = engine.register_proposal(
            make_proposal(), at="2026-12-25T08:00:00Z", actor="t"
        )
        a = engine.assign(
            tenant_id="demo-tenant",
            candidate_id="c1",
            role_id="r1",
            proposal_id=prop.id,
            assigned_at="2026-12-25T09:00:00Z",
            due_at="2026-12-25T18:00:00Z",
            actor="t",
        )
        self.store.put_assessment(a)
        sql = self.conn.calls[0][1]
        self.assertIn("assessments", sql)
        self.assertIn("ON CONFLICT (id) DO UPDATE", sql)
        self.assertEqual(self.conn.calls[0][2][0], a.id)

    def test_put_submission_child_ordinals(self):
        engine = Engine()
        prop = engine.register_proposal(
            make_proposal(), at="2026-12-25T08:00:00Z", actor="t"
        )
        a = engine.assign(
            tenant_id="t1", candidate_id="c1", role_id="r1",
            proposal_id=prop.id,
            assigned_at="2026-12-25T09:00:00Z",
            due_at="2026-12-25T18:00:00Z", actor="t",
        )
        sub = engine.submit(
            a.id,
            comments=(),
            submitted_at="2026-12-25T10:00:00Z",
            actor="t",
        )
        self.store.put_submission(sub)
        tables = [table_of(c[1]) for c in self.conn.calls]
        self.assertEqual(
            tables,
            ["submissions", "edits", "comments", "telemetry_events"],
        )

    def test_put_outcome_upserts_decision(self):
        o = Outcome(
            assessment_id="asmt_1",
            decision=Decision.HIRED,
            at="2026-12-25T15:00:00Z",
        )
        self.store.put_outcome(o, "t1")
        kind, sql, row = self.conn.calls[0]
        self.assertEqual(kind, "execute")
        self.assertIn("outcomes", sql)
        self.assertIn("ON CONFLICT (assessment_id) DO UPDATE", sql)
        self.assertEqual(row, ("asmt_1", "t1", "hired", o.at))

    def test_append_audit_writes_chain_columns(self):
        log = AuditLog()
        e = log.append(
            at="2026-12-25T00:00:00Z", actor="t", action="a.b",
            entity_type="X", entity_id="x1", tenant_id="t1",
        )
        self.store.append_audit((e,))
        kind, sql, rows = self.conn.calls[0]
        self.assertEqual(kind, "executemany")
        self.assertIn("audit_events", sql)
        row = rows[0]
        self.assertEqual(row[0], e.seq)
        self.assertEqual(row[-2], GENESIS_DIGEST)
        self.assertEqual(row[-1], e.digest)


if __name__ == "__main__":
    unittest.main()
