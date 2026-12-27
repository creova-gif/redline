"""Restart-durability tests (M2->M3).

PostgresStore is write-through: this suite proves the read path —
``Engine.hydrate`` restores persisted state on boot, the audit chain
re-verifies, and a restarted server keeps serving the lifecycle.
"""
import dataclasses
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from src.audit import AuditLog
from src.engine import Engine, EngineError
from src.schemas import AssessmentStatus, SchemaError, from_dict
from srv.api import bootstrap_key, create_server
from srv.store import MemoryStore

WEB = Path(__file__).resolve().parent.parent / "web"
PROPOSAL_DOC = json.loads((WEB / "public" / "proposal.fixture.json").read_text())
SUBMISSION_DOC = json.loads(
    (WEB / "test" / "fixture.submission.json").read_text()
)


def _req(base: str, method: str, path: str, body=None, actor="test",
         key: str = ""):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "X-Actor": actor}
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


def _run(base: str, tenant_key: str, platform_key: str
             ) -> tuple[str, str]:
    """Register + assign (open) + assign + submit/score. Returns
    (open_assessment_id, scored_report_id)."""
    _req(
        base,
        "POST",
        "/v1/proposals",
        {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
        key=platform_key,
    )

    def assign(minute: int) -> str:
        s, a = _req(
            base,
            "POST",
            "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "demo-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": f"2026-12-25T09:{minute:02d}:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
            key=tenant_key,
        )
        assert s == 201, a
        return str(a["id"])

    open_aid = assign(0)
    scored_aid = assign(1)
    sub = dict(SUBMISSION_DOC, assessment_id=scored_aid)
    s, rep = _req(base, "POST", "/v1/submissions", sub,
                  key=tenant_key)
    assert s == 201, rep
    return open_aid, str(rep["id"])


class TestEngineHydrate(unittest.TestCase):
    def _state(self):
        e = Engine()
        prop = from_dict(PROPOSAL_DOC)
        e.register_proposal(prop, at="t0", actor="t")
        a = e.assign(
            tenant_id="t1",
            candidate_id="c1",
            role_id="r1",
            proposal_id=prop.id,
            assigned_at="t1",
            due_at="t2",
            actor="t",
        )
        e.submit(a.id, submitted_at="t3", actor="t")
        e.score(
            a.id, rubric_version="v1", created_at="t4", actor="t"
        )
        return e

    def test_hydrate_restores_state(self):
        src = self._state()
        e = Engine()
        e.hydrate(
            proposals=tuple(src.proposals.values()),
            assessments=tuple(src.assessments.values()),
            submissions=tuple(src.submissions.values()),
            reports=tuple(src.reports.values()),
            audit_events=tuple(src.audit),
        )
        self.assertEqual(e.proposals, src.proposals)
        self.assertEqual(e.assessments, src.assessments)
        self.assertEqual(e.submissions, src.submissions)
        self.assertEqual(e.reports, src.reports)
        self.assertEqual(list(e.audit), list(src.audit))
        self.assertTrue(e.audit.verify())

    def test_hydrate_rejects_nonempty_engine(self):
        src = self._state()
        with self.assertRaises(EngineError):
            src.hydrate()

    def test_hydrate_broken_assessment_ref(self):
        src = self._state()
        broken = dataclasses.replace(
            next(iter(src.assessments.values())), proposal_id="prop_x"
        )
        e = Engine()
        with self.assertRaises(SchemaError):
            e.hydrate(
                proposals=tuple(src.proposals.values()),
                assessments=(broken,),
            )

    def test_hydrate_status_consistency(self):
        src = self._state()
        scored = next(iter(src.assessments.values()))
        self.assertEqual(scored.status, AssessmentStatus.SCORED)
        e = Engine()
        with self.assertRaises(SchemaError):
            # scored assessment without its report
            e.hydrate(
                proposals=tuple(src.proposals.values()),
                assessments=tuple(src.assessments.values()),
                submissions=tuple(src.submissions.values()),
            )

    def test_hydrate_broken_audit_chain_fails(self):
        src = self._state()
        events = tuple(src.audit)
        # drop a mid-chain event: the digest link no longer verifies
        gap = events[:2] + events[3:]
        e = Engine()
        with self.assertRaises(SchemaError):
            e.hydrate(audit_events=gap)


class TestRestartDurability(unittest.TestCase):
    """The pilot case: server restarts mid-lifecycle, state survives."""

    def test_restart_continues_lifecycle(self):
        store = MemoryStore()
        tenant_key, _ = bootstrap_key(store, "tenant:demo-tenant")
        platform_key, _ = bootstrap_key(store, "platform")
        httpd_a: ThreadingHTTPServer = create_server(store, port=0)
        base_a = f"http://127.0.0.1:{httpd_a.server_address[1]}"
        ta = threading.Thread(target=httpd_a.serve_forever)
        ta.start()
        try:
            open_aid, report_id = _run(base_a, tenant_key, platform_key)
            events_before = len(store.audit_events)
        finally:
            httpd_a.shutdown()
            httpd_a.server_close()
            ta.join(timeout=5)

        # --- restart: fresh server process over the same store ---
        httpd_b = create_server(store, port=0)
        base_b = f"http://127.0.0.1:{httpd_b.server_address[1]}"
        tb = threading.Thread(target=httpd_b.serve_forever)
        tb.start()
        try:
            status, rep = _req(base_b, "GET", f"/v1/reports/{report_id}",
                           key=tenant_key)
            self.assertEqual(status, 200, rep)
            self.assertEqual(rep["id"], report_id)

            status, a = _req(base_b, "GET", f"/v1/assessments/{open_aid}",
                         key=tenant_key)
            self.assertEqual(status, 200)
            self.assertEqual(a["status"], "assigned")

            # the open assessment still accepts a submission post-restart
            sub = dict(SUBMISSION_DOC, assessment_id=open_aid)
            status, rep2 = _req(base_b, "POST", "/v1/submissions", sub,
                                key=tenant_key)
            self.assertEqual(status, 201, rep2)

            # audit continues the same chain — no re-genesis, no gap
            self.assertEqual(
                len(store.audit_events), events_before + 2
            )
            seqs = [e.seq for e in store.audit_events]
            self.assertEqual(seqs, list(range(len(seqs))))
            self.assertTrue(AuditLog(store.audit_events).verify())
        finally:
            httpd_b.shutdown()
            httpd_b.server_close()
            tb.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
