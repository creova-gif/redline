"""API contract tests for srv.api (M2->M3).

Runs the real stdlib HTTP server on an ephemeral port in a thread and
exercises it with urllib — the same wire path the Next.js proxy uses.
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

TENANT_KEY = ""
PLATFORM_KEY = ""


def _req(
    base: str, method: str, path: str, body=None, actor="test",
    key: str | None = None,  # None -> TENANT_KEY; "" -> no credential
):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "X-Actor": actor}
    k = TENANT_KEY if key is None else key
    if k:
        headers["X-Api-Key"] = k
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


class ApiTestCase(unittest.TestCase):
    store: MemoryStore
    httpd: ThreadingHTTPServer
    port: int
    base: str
    thread: threading.Thread
    n: int = 0

    @classmethod
    def setUpClass(cls):
        global TENANT_KEY, PLATFORM_KEY
        cls.store = MemoryStore()
        TENANT_KEY, _ = bootstrap_key(cls.store, "tenant:demo-tenant")
        PLATFORM_KEY, _ = bootstrap_key(cls.store, "platform")
        cls.httpd = create_server(cls.store, port=0)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def assign(self) -> str:
        # stable_id is content-derived — vary assigned_at per assignment
        type(self).n += 1
        status, doc = _req(
            self.base,
            "POST",
            "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "demo-candidate",
                "role_id": "demo-role",
                "proposal_id": PROPOSAL_DOC["id"],
                "assigned_at": f"2026-12-25T09:{type(self).n % 60:02d}:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
        )
        self.assertEqual(status, 201, doc)
        return str(doc["id"])

    def test_healthz(self):
        status, doc = _req(self.base, "GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertTrue(doc["ok"])

    def test_full_flow_proposal_assign_submit_report(self):
        status, doc = _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        self.assertEqual(status, 201, doc)
        aid = self.assign()

        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, report = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 201, report)
        self.assertEqual(report["type"], "ScoreReport")
        self.assertEqual(report["assessment_id"], aid)
        dims = {s["dimension"]: s["score"] for s in report["scores"]}
        # fixture comments + replaces the single planted flaw, AI used
        self.assertEqual(dims["questioned"], 1.0)
        self.assertEqual(dims["fixed"], 1.0)
        self.assertEqual(dims["directed_ai"], 1.0)

        status, fetched = _req(self.base, "GET", f"/v1/reports/{report['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(fetched, report)

        status, a = _req(self.base, "GET", f"/v1/assessments/{aid}")
        self.assertEqual(status, 200)
        self.assertEqual(a["status"], "scored")

        # write-through: submissions + reports + audit all persisted
        self.assertEqual(len(self.store.submissions), 1)
        self.assertEqual(len(self.store.reports), 1)
        self.assertGreaterEqual(len(self.store.audit_events), 3)

    def test_cross_tenant_submission_rejected(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        aid = self.assign()
        sub = dict(SUBMISSION_DOC, assessment_id=aid, tenant_id="evil-tenant")
        status, _err = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 403)
        self.assertIn("tenant", _err["error"])

    def test_unknown_assessment_404(self):
        sub = dict(SUBMISSION_DOC, assessment_id="asmt_nonexistent")
        status, _err = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 404)

    def test_bad_json_400(self):
        req = urllib.request.Request(
            self.base + "/v1/submissions",
            data=b"{not json",
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req) as r:
                status = r.status
        except urllib.error.HTTPError as e:
            status = e.code
        self.assertEqual(status, 400)

    def test_wrong_doc_type_400(self):
        status, _err = _req(
            self.base, "POST", "/v1/submissions", PROPOSAL_DOC
        )
        self.assertEqual(status, 400)

    def test_assign_unknown_proposal_409(self):
        status, _err = _req(
            self.base,
            "POST",
            "/v1/assessments",
            {
                "tenant_id": "demo-tenant",
                "candidate_id": "c",
                "role_id": "r",
                "proposal_id": "prop_missing",
                "assigned_at": "2026-12-25T09:00:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
        )
        self.assertEqual(status, 409)

    def test_resubmit_scored_assessment_409(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        aid = self.assign()
        sub = dict(SUBMISSION_DOC, assessment_id=aid)
        status, _ = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 201)
        sub2 = dict(SUBMISSION_DOC, assessment_id=aid,
                    submitted_at="2026-12-25T12:00:00Z")
        status, _err = _req(self.base, "POST", "/v1/submissions", sub2)
        self.assertEqual(status, 409)

    def test_list_assessments(self):
        status, doc = _req(self.base, "GET", "/v1/assessments")
        self.assertEqual(status, 200)
        self.assertIn("assessments", doc)


if __name__ == "__main__":
    unittest.main()
