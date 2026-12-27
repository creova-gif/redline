"""Candidate invite-token tests (M2->M3, ADR-012).

The rlc_ invite is the whole credential: it pins one assessment, is
hash-only at rest, revocable per-invite, and never exposes a tenant
key to the candidate browser. The invite doc is redacted — no flaws,
no ground-truth fixes, no tenant internals.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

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


class CandidateApiTestCase(unittest.TestCase):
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

    def _assessment(self, due_at: str = "2099-01-01T00:00:00Z") -> str:
        """Register proposal + assign under demo-tenant → aid."""
        _req(
            self.base, "POST", "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=self.platform_key,
        )
        type(self).n += 1
        s, a = _req(
            self.base, "POST", "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "demo-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": f"2026-12-25T09:{type(self).n % 60:02d}:00Z",
                "due_at": due_at,
            },
            key=self.tenant_key,
        )
        self.assertEqual(s, 201, a)
        return str(a["id"])

    def _invite(self, aid: str) -> dict:
        s, doc = _req(
            self.base, "POST", f"/v1/assessments/{aid}/invite",
            {"now": NOW}, key=self.tenant_key,
        )
        self.assertEqual(s, 201, doc)
        return doc

    # -- minting ---------------------------------------------------------

    def test_mint_invite_returns_token_and_path(self):
        aid = self._assessment()
        doc = self._invite(aid)
        self.assertTrue(doc["token"].startswith("rlc_"))
        self.assertTrue(doc["path"].startswith("/a/rlc_"))
        self.assertEqual(doc["assessment_id"], aid)
        # minted event is chain-attested
        ev = self.store.audit_events[-1]
        self.assertEqual(ev.action, "invite.minted")
        self.assertTrue(ev.actor.startswith("apikey:"))

    def test_mint_invite_requires_tenant_key(self):
        aid = self._assessment()
        status, _ = _req(
            self.base, "POST", f"/v1/assessments/{aid}/invite", {}
        )
        self.assertEqual(status, 401)
        status, _ = _req(
            self.base, "POST", f"/v1/assessments/{aid}/invite", {},
            key=self.platform_key,
        )
        self.assertEqual(status, 403)
        status, _ = _req(
            self.base, "POST", f"/v1/assessments/{aid}/invite", {},
            key=self.other_key,
        )
        self.assertEqual(status, 404)

    # -- the redacted doc -------------------------------------------------

    def test_invite_doc_is_redacted(self):
        aid = self._assessment()
        token = self._invite(aid)["token"]
        status, doc = _req(self.base, "GET", f"/v1/invite/{token}")
        self.assertEqual(status, 200, doc)
        self.assertEqual(doc["type"], "CandidateInvite")
        self.assertEqual(doc["assessment_id"], aid)
        self.assertEqual(doc["proposal"]["title"], PROPOSAL_DOC["title"])
        blob = json.dumps(doc)
        # the scored surface never reaches the candidate
        for leak in (
            "flaws", "ground_truth", "anchor", "tenant_id",
            "candidate_id", "demo-tenant",
        ):
            self.assertNotIn(leak, blob)

    def test_forged_invite_404(self):
        status, _ = _req(self.base, "GET", "/v1/invite/rlc_forged")
        self.assertEqual(status, 404)

    # -- token-pinned submission ------------------------------------------

    def test_candidate_submit_acceptance_no_score_leak(self):
        aid = self._assessment()
        token = self._invite(aid)["token"]
        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, doc = _req(
            self.base, "POST", f"/v1/invite/{token}/submit", sub
        )
        self.assertEqual(status, 201, doc)
        self.assertEqual(doc["type"], "SubmissionAccepted")
        self.assertEqual(doc["assessment_id"], aid)
        self.assertTrue(doc["attestation"]["digest"])
        blob = json.dumps(doc)
        for leak in ("scores", "result_tag", "dimension"):
            self.assertNotIn(leak, blob)
        # candidate actor is the token, not a spoofable header
        cand_events = [
            e for e in self.store.audit_events
            if e.actor.startswith("candidate:")
        ]
        self.assertEqual(len(cand_events), 2)  # submitted + scored

    def test_candidate_submit_pinned_to_assessment(self):
        aid = self._assessment()
        other_aid = self._assessment()
        token = self._invite(aid)["token"]
        sub = dict(SUBMISSION_DOC, assessment_id=other_aid)
        status, err = _req(
            self.base, "POST", f"/v1/invite/{token}/submit", sub
        )
        self.assertEqual(status, 403)
        self.assertIn("bound to a different assessment", err["error"])

    def test_candidate_submit_tenant_mismatch_403(self):
        aid = self._assessment()
        token = self._invite(aid)["token"]
        sub = dict(
            SUBMISSION_DOC, assessment_id=aid, tenant_id="other-tenant"
        )
        status, _ = _req(
            self.base, "POST", f"/v1/invite/{token}/submit", sub
        )
        self.assertEqual(status, 403)

    def test_candidate_submit_tenant_injected_when_omitted(self):
        """The invite doc is redacted — candidates never see tenant_id,
        so the server pins it from the token's assessment."""
        aid = self._assessment()
        token = self._invite(aid)["token"]
        sub = {
            k: v for k, v in SUBMISSION_DOC.items() if k != "tenant_id"
        }
        sub["assessment_id"] = aid
        status, doc = _req(
            self.base, "POST", f"/v1/invite/{token}/submit", sub
        )
        self.assertEqual(status, 201, doc)
        self.assertEqual(doc["type"], "SubmissionAccepted")
        # landed under the pinned tenant, not a caller-supplied one
        s, a = _req(
            self.base, "GET", f"/v1/assessments/{aid}",
            key=self.tenant_key,
        )
        self.assertEqual(s, 200)
        self.assertEqual(a["tenant_id"], "demo-tenant")
        self.assertEqual(a["status"], "scored")

    def test_candidate_submit_past_due_409(self):
        """Deadline enforcement is wall-clock at ingest — the declared
        submitted_at can't backdate a late submit past the check."""
        aid = self._assessment(due_at="2020-01-01T00:00:00Z")
        token = self._invite(aid)["token"]
        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, err = _req(
            self.base, "POST", f"/v1/invite/{token}/submit", sub
        )
        self.assertEqual(status, 409)
        self.assertIn("past due", err["error"])
        # the invite doc itself still resolves — closed, not broken
        s, doc = _req(self.base, "GET", f"/v1/invite/{token}")
        self.assertEqual(s, 200)
        self.assertEqual(doc["status"], "assigned")

    def test_forged_token_submit_403(self):
        sub = dict(SUBMISSION_DOC, assessment_id="asmt_x")
        status, _ = _req(
            self.base, "POST", "/v1/invite/rlc_forged/submit", sub
        )
        self.assertEqual(status, 403)

    # -- revocation --------------------------------------------------------

    def test_revoke_kills_invite(self):
        aid = self._assessment()
        inv = self._invite(aid)
        status, doc = _req(
            self.base, "DELETE",
            f"/v1/assessments/{aid}/invite/{inv['token_id']}?now={NOW}",
            key=self.tenant_key,
        )
        self.assertEqual(status, 200, doc)
        self.assertTrue(doc["revoked"])
        ev = self.store.audit_events[-1]
        self.assertEqual(ev.action, "invite.revoked")
        status, _ = _req(
            self.base, "GET", f"/v1/invite/{inv['token']}"
        )
        self.assertEqual(status, 404)
        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, _ = _req(
            self.base, "POST",
            f"/v1/invite/{inv['token']}/submit", sub,
        )
        self.assertEqual(status, 403)

    def test_revoke_scoped_to_assessment_and_tenant(self):
        aid = self._assessment()
        other_aid = self._assessment()
        inv = self._invite(aid)
        # can't revoke under a different assessment id
        status, _ = _req(
            self.base, "DELETE",
            f"/v1/assessments/{other_aid}/invite/{inv['token_id']}",
            key=self.tenant_key,
        )
        self.assertEqual(status, 404)
        # can't revoke from another tenant
        status, _ = _req(
            self.base, "DELETE",
            f"/v1/assessments/{aid}/invite/{inv['token_id']}",
            key=self.other_key,
        )
        self.assertEqual(status, 404)
        # token still live
        status, _ = _req(self.base, "GET", f"/v1/invite/{inv['token']}")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
