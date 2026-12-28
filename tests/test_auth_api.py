"""API-key auth tests (M2->M3, ADR-011).

The tenant boundary is the credential, not the request body: every
/v1 route resolves X-Api-Key server-side and scopes reads/writes to
the key's tenant. Platform keys administer the proposal library and
cannot reach tenant data. Revocation kills the key immediately.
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


def _req(base, method, path, body=None, key="", headers=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if key:
        h["X-Api-Key"] = key
    h.update(headers or {})
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=h
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class AuthApiTestCase(unittest.TestCase):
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

    def _scored_report(self) -> tuple[str, str]:
        """Demo-tenant lifecycle → (assessment_id, report_id)."""
        _req(
            self.base, "POST", "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=self.platform_key,
        )
        # stable_id is content-derived — vary assigned_at per call
        type(self).n += 1
        s, a = _req(
            self.base, "POST", "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "demo-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": f"2026-12-25T09:{type(self).n % 60:02d}:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
            key=self.tenant_key,
        )
        self.assertEqual(s, 201, a)
        sub = dict(SUBMISSION_DOC, assessment_id=a["id"])
        s, rep = _req(
            self.base, "POST", "/v1/submissions", sub,
            key=self.tenant_key,
        )
        self.assertEqual(s, 201, rep)
        return str(a["id"]), str(rep["id"])

    # -- credential checks ---------------------------------------------

    def test_no_key_401(self):
        status, _ = _req(self.base, "GET", "/v1/assessments")
        self.assertEqual(status, 401)

    def test_garbage_key_401(self):
        status, _ = _req(
            self.base, "GET", "/v1/assessments", key="rlk_forged"
        )
        self.assertEqual(status, 401)
        status, _ = _req(
            self.base, "GET", "/v1/assessments", key="not-even-a-key"
        )
        self.assertEqual(status, 401)

    def test_revoked_key_401(self):
        k, rec = bootstrap_key(self.store, "tenant:rev-tenant")
        self.assertTrue(self.store.revoke_api_key(
            rec.id, "2026-12-25T12:00:00Z"))
        status, _ = _req(self.base, "GET", "/v1/assessments", key=k)
        self.assertEqual(status, 401)

    # -- scope enforcement ----------------------------------------------

    def test_platform_key_cannot_read_tenant_data(self):
        status, _ = _req(
            self.base, "GET", "/v1/assessments", key=self.platform_key
        )
        self.assertEqual(status, 403)

    def test_tenant_key_cannot_register_proposals(self):
        status, _ = _req(
            self.base, "POST", "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 403)

    def test_proposals_require_a_key(self):
        status, _ = _req(
            self.base, "POST", "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
        )
        self.assertEqual(status, 401)

    def test_proposal_library_reads_any_scope(self):
        """GET /v1/proposals is the shared library: tenants read it to
        pick proposals for assignment, platform administers it."""
        self._scored_report()  # seeds a proposal under platform key
        for key in (self.tenant_key, self.platform_key):
            with self.subTest(key=key):
                status, doc = _req(
                    self.base, "GET", "/v1/proposals", key=key
                )
                self.assertEqual(status, 200, doc)
                ids = [p["id"] for p in doc["proposals"]]
                self.assertIn(PROPOSAL_DOC["id"], ids)
                # employers are the flaw audience — the library is
                # not redacted for them
                prop = next(
                    p for p in doc["proposals"]
                    if p["id"] == PROPOSAL_DOC["id"]
                )
                self.assertIn("flaws", prop)
        status, single = _req(
            self.base, "GET",
            f"/v1/proposals/{PROPOSAL_DOC['id']}",
            key=self.tenant_key,
        )
        self.assertEqual(status, 200)
        self.assertEqual(single["id"], PROPOSAL_DOC["id"])

    def test_proposal_reads_require_a_key(self):
        status, _ = _req(self.base, "GET", "/v1/proposals")
        self.assertEqual(status, 401)

    def test_unknown_proposal_404(self):
        self._scored_report()
        status, _ = _req(
            self.base, "GET", "/v1/proposals/prop_nope",
            key=self.tenant_key,
        )
        self.assertEqual(status, 404)

    # -- tenant scoping --------------------------------------------------

    def test_assessment_list_is_tenant_scoped(self):
        aid, _ = self._scored_report()
        s, doc = _req(
            self.base, "GET", "/v1/assessments", key=self.tenant_key
        )
        self.assertEqual(s, 200)
        self.assertIn(aid, [a["id"] for a in doc["assessments"]])
        s, doc = _req(
            self.base, "GET", "/v1/assessments", key=self.other_key
        )
        self.assertEqual(s, 200)
        self.assertNotIn(aid, [a["id"] for a in doc["assessments"]])

    def test_report_list_is_tenant_scoped(self):
        _aid, rid = self._scored_report()
        status, doc = _req(
            self.base, "GET", "/v1/reports", key=self.tenant_key
        )
        self.assertEqual(status, 200)
        self.assertIn(rid, [r["id"] for r in doc["reports"]])
        self.assertTrue(
            all(r["tenant_id"] == "demo-tenant" for r in doc["reports"])
        )
        s, other = _req(
            self.base, "GET", "/v1/reports", key=self.other_key
        )
        self.assertEqual(s, 200)
        self.assertNotIn(rid, [r["id"] for r in other["reports"]])

    def test_cross_tenant_reads_404_not_403(self):
        # 404, not 403: don't leak that the resource exists at all
        aid, rid = self._scored_report()
        for path in (f"/v1/assessments/{aid}", f"/v1/reports/{rid}"):
            status, _ = _req(self.base, "GET", path, key=self.other_key)
            self.assertEqual(status, 404, path)

    def test_assign_tenant_mismatch_403(self):
        status, err = _req(
            self.base, "POST", "/v1/assessments",
            {
                "tenant_id": "other-tenant",
                "candidate_id": "c", "role_id": "r",
                "proposal_id": "p",
                "assigned_at": "2026-12-25T09:00:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
            key=self.tenant_key,
        )
        self.assertEqual(status, 403)
        self.assertIn("API key", err["error"])

    def test_submission_tenant_mismatch_403(self):
        aid, _ = self._scored_report()
        sub = dict(
            SUBMISSION_DOC, assessment_id=aid, tenant_id="other-tenant"
        )
        status, err = _req(
            self.base, "POST", "/v1/submissions", sub,
            key=self.tenant_key,
        )
        self.assertEqual(status, 403)
        self.assertIn("API key", err["error"])

    def test_outcome_cross_tenant_404(self):
        aid, _ = self._scored_report()
        status, _ = _req(
            self.base, "POST", "/v1/outcomes",
            {"assessment_id": aid, "decision": "hired",
             "at": "2026-12-25T15:00:00Z", "now": "2026-12-25T16:00:00Z"},
            key=self.other_key,
        )
        self.assertEqual(status, 404)

    # -- open routes -----------------------------------------------------

    def test_healthz_stays_open(self):
        status, doc = _req(self.base, "GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertTrue(doc["ok"])

    # -- actor attribution ------------------------------------------------

    def test_audit_actor_is_key_derived(self):
        self._scored_report()
        actors = {e.actor for e in self.store.audit_events}
        self.assertTrue(
            all(a.startswith("apikey:") for a in actors), actors
        )


if __name__ == "__main__":
    unittest.main()
