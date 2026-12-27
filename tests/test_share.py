"""Proof-of-work share tests (M2->M3, wedge #35).

Exercises the license-gated share endpoint and the public, redacted
/v1/share/{token} view over the real wire.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from ee.license import Tier, issue_license
from srv.api import bootstrap_key, create_server
from srv.share import mint_share_token
from srv.store import MemoryStore

WEB = Path(__file__).resolve().parent.parent / "web"
PROPOSAL_DOC = json.loads((WEB / "public" / "proposal.fixture.json").read_text())
SUBMISSION_DOC = json.loads(
    (WEB / "test" / "fixture.submission.json").read_text()
)

SECRET = "unit-test-share-secret"
NOW = "2026-12-25T10:00:00Z"


def _license(**kw) -> str:
    return issue_license(
        licensee=kw.get("licensee", "Test Co"),
        tier=kw.get("tier", Tier.STARTUP),
        issued_at=kw.get("issued_at", "2026-01-01T00:00:00Z"),
        expires_at=kw.get("expires_at", "2027-01-01T00:00:00Z"),
        secret=kw.get("secret", SECRET),
    )


TENANT_KEY = ""
PLATFORM_KEY = ""


def _req(base: str, method: str, path: str, body=None, actor="test",
         key: str | None = None):  # None -> TENANT_KEY; "" -> none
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


class ShareTestCase(unittest.TestCase):
    store: MemoryStore
    httpd: ThreadingHTTPServer
    base: str
    thread: threading.Thread
    n: int = 0

    @classmethod
    def setUpClass(cls):
        global TENANT_KEY, PLATFORM_KEY
        cls.store = MemoryStore()
        TENANT_KEY, _ = bootstrap_key(cls.store, "tenant:demo-tenant")
        PLATFORM_KEY, _ = bootstrap_key(cls.store, "platform")
        cls.httpd = create_server(cls.store, port=0, secret=SECRET)
        port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def _report_id(self) -> str:
        _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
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
                # stable_id is content-derived — vary assigned_at
                "assigned_at": f"2026-12-25T09:{type(self).n % 60:02d}:00Z",
                "due_at": "2026-12-25T18:00:00Z",
            },
        )
        self.assertEqual(status, 201, doc)
        sub = dict(SUBMISSION_DOC, assessment_id=doc["id"])
        status, report = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(status, 201, report)
        return str(report["id"])

    def test_share_flow_public_proof(self):
        rid = self._report_id()
        status, doc = _req(
            self.base,
            "POST",
            f"/v1/reports/{rid}/share",
            {"license": _license(), "now": NOW},
        )
        self.assertEqual(status, 201, doc)
        self.assertEqual(doc["report_id"], rid)
        self.assertTrue(doc["path"].startswith("/proof/"))

        status, proof = _req(
            self.base, "GET", f"/v1/share/{doc['token']}", key=""
        )
        self.assertEqual(status, 200, proof)
        self.assertEqual(proof["type"], "ProofOfWork")
        self.assertEqual(proof["report_id"], rid)
        dims = {s["dimension"]: s["score"] for s in proof["scores"]}
        self.assertEqual(dims["questioned"], 1.0)
        # redaction: no tenant internals, candidate ids, or flaw evidence
        blob = json.dumps(proof)
        for leak in ("tenant_id", "candidate_id", "demo-tenant", "flaw"):
            self.assertNotIn(leak, blob)
        att = proof["attestation"]
        self.assertEqual(att["action"], "assessment.scored")
        self.assertTrue(att["digest"])

    def test_share_requires_license(self):
        rid = self._report_id()
        status, _err = _req(
            self.base, "POST", f"/v1/reports/{rid}/share", {"now": NOW}
        )
        self.assertEqual(status, 400)

    def test_share_forged_license_403(self):
        rid = self._report_id()
        status, _err = _req(
            self.base,
            "POST",
            f"/v1/reports/{rid}/share",
            {"license": "AAAA.forged", "now": NOW},
        )
        self.assertEqual(status, 403)

    def test_share_expired_license_403(self):
        rid = self._report_id()
        lic = _license(expires_at="2026-06-01T00:00:00Z")
        status, _err = _req(
            self.base,
            "POST",
            f"/v1/reports/{rid}/share",
            {"license": lic, "now": NOW},
        )
        self.assertEqual(status, 403)

    def test_share_unknown_report_404(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/reports/rep_missing/share",
            {"license": _license(), "now": NOW},
        )
        self.assertEqual(status, 404)

    def test_share_no_secret_configured_403(self):
        store = MemoryStore()  # no secret on the server below
        k, _ = bootstrap_key(store, "tenant:demo-tenant")
        httpd = create_server(store, port=0)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever)
        t.start()
        try:
            status, _err = _req(
                f"http://127.0.0.1:{port}",
                "POST",
                "/v1/reports/rep_x/share",
                {"license": _license(), "now": NOW},
                key=k,
            )
            self.assertEqual(status, 403)
            self.assertIn("not configured", _err["error"])
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=5)

    def test_public_proof_forged_token_403(self):
        status, _ = _req(self.base, "GET", "/v1/share/AAAA.forged", key="")
        self.assertEqual(status, 403)

    def test_public_proof_unknown_report_404(self):
        # a properly-signed token for a report that doesn't exist
        token = mint_share_token(
            report_id="rep_missing", issued_at=NOW, secret=SECRET
        )
        status, _ = _req(self.base, "GET", f"/v1/share/{token}", key="")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
