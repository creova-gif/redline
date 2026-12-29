"""Org-data API tests — roles + candidates (self-serve install path).

On Postgres these tables carry the FKs that ``assign`` depends on, so
they must be creatable through the API, not just SQL seeding. Scoped
to the key's tenant like every other /v1 route.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from srv.api import bootstrap_key, create_server
from srv.store import MemoryStore


def _req(base, method, path, body=None, key=""):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if key:
        h["X-Api-Key"] = key
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=h
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class OrgApiTestCase(unittest.TestCase):
    store: MemoryStore
    httpd: ThreadingHTTPServer
    base: str
    thread: threading.Thread
    tenant_key = ""
    other_key = ""

    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.tenant_key, _ = bootstrap_key(cls.store, "tenant:demo-tenant")
        cls.other_key, _ = bootstrap_key(cls.store, "tenant:other-tenant")
        cls.httpd = create_server(cls.store, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.daemon = True
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(timeout=5)

    def test_role_create_and_list(self):
        status, role = _req(
            self.base,
            "POST",
            "/v1/roles",
            {"title": "Ops Analyst", "domain": "ops"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 201, role)
        self.assertTrue(role["id"].startswith("role_"))
        self.assertEqual(role["public_slug"], "ops-analyst")

        status, body = _req(
            self.base, "GET", "/v1/roles", key=self.tenant_key
        )
        self.assertEqual(status, 200)
        ids = [r["id"] for r in body["roles"]]
        self.assertIn(role["id"], ids)

    def test_role_tenant_isolation(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/roles",
            {"title": "Only Mine", "domain": "freight"},
            key=self.other_key,
        )
        self.assertEqual(status, 201)
        status, body = _req(
            self.base, "GET", "/v1/roles", key=self.tenant_key
        )
        titles = [r["title"] for r in body["roles"]]
        self.assertNotIn("Only Mine", titles)

    def test_role_validation(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/roles",
            {"title": "No domain"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 400)
        status, _ = _req(
            self.base,
            "POST",
            "/v1/roles",
            {"title": "Bad", "domain": "nonsense"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 400)

    def test_candidate_create_and_list(self):
        status, cand = _req(
            self.base,
            "POST",
            "/v1/candidates",
            {"display_name": "Ada", "external_ref": "ats-42"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 201, cand)
        self.assertTrue(cand["id"].startswith("cand_"))

        status, body = _req(
            self.base, "GET", "/v1/candidates", key=self.tenant_key
        )
        self.assertEqual(status, 200)
        ids = [c["id"] for c in body["candidates"]]
        self.assertIn(cand["id"], ids)

    def test_org_routes_require_key(self):
        for path in ("/v1/roles", "/v1/candidates"):
            status, _ = _req(self.base, "GET", path)
            self.assertEqual(status, 401, path)


if __name__ == "__main__":
    unittest.main()
