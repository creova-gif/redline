"""Partner-verifiable audit endpoint tests (M2->M3, ADR-013).

GET /v1/audit returns the caller-tenant's own events verbatim —
digest and prev_digest included — plus the global chain head and a
server-side re-verification flag. A partner can recompute every
returned digest client-side and prove their slice was not tampered
with; pinning the head externally binds the whole shared chain.
"""
import hashlib
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from src.audit import GENESIS_DIGEST
from srv.api import bootstrap_key, create_server
from srv.store import MemoryStore

WEB = Path(__file__).resolve().parent.parent / "web"
PROPOSAL_DOC = json.loads((WEB / "public" / "proposal.fixture.json").read_text())
SUBMISSION_DOC = json.loads(
    (WEB / "test" / "fixture.submission.json").read_text()
)

NOW = "2026-12-25T10:00:00Z"


def _req(base, method, path, body=None, key=""):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-Api-Key"] = key
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _recompute_digest(event: dict) -> str:
    """Client-side re-verification: sha256 over the canonical event
    body (digest excluded) — the same recipe as src.audit."""
    body = {k: v for k, v in event.items() if k != "digest"}
    canonical = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class AuditApiTestCase(unittest.TestCase):
    store: MemoryStore
    httpd: ThreadingHTTPServer
    base: str
    thread: threading.Thread
    tenant_key = ""
    other_key = ""
    platform_key = ""
    n: int = 0

    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.tenant_key, _ = bootstrap_key(cls.store, "tenant:demo-tenant")
        cls.other_key, _ = bootstrap_key(cls.store, "tenant:other-tenant")
        cls.platform_key, _ = bootstrap_key(cls.store, "platform")
        cls.httpd = create_server(cls.store, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def _work(self, key: str, tenant: str) -> str:
        """assign + submit + score under tenant → assessment id."""
        _req(
            self.base, "POST", "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=self.platform_key,
        )
        type(self).n += 1
        s, a = _req(
            self.base, "POST", "/v1/assessments",
            {
                "tenant_id": tenant,
                "candidate_id": "cand",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": f"2026-12-25T09:{type(self).n % 60:02d}:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
            key=key,
        )
        self.assertEqual(s, 201, a)
        aid = str(a["id"])
        sub = dict(
            SUBMISSION_DOC,
            assessment_id=aid,
            tenant_id=tenant,
            submitted_at=f"2026-12-25T10:{type(self).n % 60:02d}:00Z",
        )
        s, _ = _req(self.base, "POST", "/v1/submissions", sub, key=key)
        self.assertEqual(s, 201)
        return aid

    def test_audit_requires_tenant_key(self):
        status, _ = _req(self.base, "GET", "/v1/audit")
        self.assertEqual(status, 401)

    def test_audit_platform_key_403(self):
        """Platform keys administer the proposal library only — they
        hold no tenant data, so the audit surface 403s them."""
        status, _ = _req(
            self.base, "GET", "/v1/audit", key=self.platform_key
        )
        self.assertEqual(status, 403)

    def test_audit_events_scoped_and_complete(self):
        aid = self._work(self.tenant_key, "demo-tenant")
        self._work(self.other_key, "other-tenant")
        status, doc = _req(
            self.base, "GET", "/v1/audit", key=self.tenant_key
        )
        self.assertEqual(status, 200, doc)
        self.assertEqual(doc["type"], "AuditVerify")
        self.assertTrue(doc["verified"])
        self.assertEqual(doc["genesis"], GENESIS_DIGEST)
        # every returned event belongs to the caller's tenant
        events = doc["events"]
        self.assertGreater(len(events), 0)
        self.assertTrue(
            all(e["tenant_id"] == "demo-tenant" for e in events)
        )
        # the tenant's full lifecycle is there
        actions = {e["action"] for e in events}
        self.assertIn("assessment.assigned", actions)
        self.assertIn("submission.received", actions)
        self.assertIn("assessment.scored", actions)
        self.assertTrue(
            any(e["entity_id"] == aid for e in events)
        )
        # other-tenant events exist on the shared chain but stay
        # invisible — the chain_length exceeds the visible slice
        status, other = _req(
            self.base, "GET", "/v1/audit", key=self.other_key
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            other["chain_length"], doc["chain_length"]
        )  # same shared chain
        self.assertLess(len(events), doc["chain_length"])

    def test_audit_digests_recompute_client_side(self):
        """The partner-facing guarantee: every returned event's
        digest recomputes from its own body — tampered history is
        detectable without trusting the server."""
        self._work(self.tenant_key, "demo-tenant")
        _, doc = _req(self.base, "GET", "/v1/audit", key=self.tenant_key)
        for e in doc["events"]:
            self.assertEqual(
                e["digest"],
                _recompute_digest(e),
                f"digest mismatch at seq {e['seq']}",
            )
        # seqs are strictly increasing within the tenant's slice
        seqs = [e["seq"] for e in doc["events"]]
        self.assertEqual(seqs, sorted(seqs))
        # head commits to the shared chain tail
        self.assertIsNotNone(doc["head"])
        self.assertEqual(len(doc["head"]["digest"]), 64)

    def test_audit_head_advances_with_writes(self):
        _, before = _req(
            self.base, "GET", "/v1/audit", key=self.tenant_key
        )
        self._work(self.tenant_key, "demo-tenant")
        _, after = _req(
            self.base, "GET", "/v1/audit", key=self.tenant_key
        )
        self.assertGreater(after["chain_length"], before["chain_length"])
        self.assertNotEqual(
            after["head"]["digest"], before["head"]["digest"]
        )


if __name__ == "__main__":
    unittest.main()
