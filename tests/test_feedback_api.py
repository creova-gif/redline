"""Wire tests for the open feedback intake (M2→M3).

POST /v1/feedback needs no credential — candidates and visitors hold
none. A tenant key on the request binds the row; GET is keyed
(platform sees all, tenant sees own).
"""
import json
import threading
import unittest
import urllib.error
import urllib.request

from srv.api import bootstrap_key, create_server
from srv.store import MemoryStore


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


class FeedbackTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.tenant_key, _ = bootstrap_key(cls.store, "tenant:demo-tenant")
        cls.platform_key, _ = bootstrap_key(cls.store, "platform")
        cls.httpd = create_server(cls.store, host="127.0.0.1", port=0)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.daemon = True
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def test_open_post_no_key(self):
        status, doc = _req(
            self.base,
            "POST",
            "/v1/feedback",
            {"source": "visitor", "body": "the demo doc confused me"},
        )
        self.assertEqual(status, 201, doc)
        self.assertEqual(doc["type"], "Feedback")
        fb = self.store.feedback[-1]
        self.assertEqual(fb.tenant_id, "")
        self.assertEqual(fb.source, "visitor")
        # write is chain-attested even though it's anonymous
        ev = self.store.audit_events[-1]
        self.assertEqual(ev.action, "feedback.received")
        self.assertEqual(ev.actor, "api:anonymous")
        self.assertEqual(ev.tenant_id, "")

    def test_tenant_key_binds_row(self):
        status, doc = _req(
            self.base,
            "POST",
            "/v1/feedback",
            {"source": "employer", "body": "want bulk invites"},
            key=self.tenant_key,
        )
        self.assertEqual(status, 201, doc)
        self.assertEqual(self.store.feedback[-1].tenant_id, "demo-tenant")
        self.assertTrue(
            self.store.audit_events[-1].actor.startswith("apikey:")
        )

    def test_missing_fields_400(self):
        status, _ = _req(
            self.base, "POST", "/v1/feedback", {"source": "visitor"}
        )
        self.assertEqual(status, 400)
        status, _ = _req(
            self.base, "POST", "/v1/feedback", {"body": "", "source": "x"}
        )
        self.assertEqual(status, 400)

    def test_oversized_body_400(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/feedback",
            {"source": "visitor", "body": "x" * 4001},
        )
        self.assertEqual(status, 400)

    def test_get_requires_key(self):
        status, _ = _req(self.base, "GET", "/v1/feedback")
        self.assertEqual(status, 401)

    def test_get_scopes(self):
        _req(
            self.base,
            "POST",
            "/v1/feedback",
            {"source": "visitor", "body": "anon note"},
        )
        _req(
            self.base,
            "POST",
            "/v1/feedback",
            {"source": "employer", "body": "tenant note"},
            key=self.tenant_key,
        )
        # platform sees all
        s, all_doc = _req(
            self.base, "GET", "/v1/feedback", key=self.platform_key
        )
        self.assertEqual(s, 200, all_doc)
        self.assertGreaterEqual(len(all_doc["feedback"]), 2)
        # tenant sees only its own
        s, own_doc = _req(
            self.base, "GET", "/v1/feedback", key=self.tenant_key
        )
        self.assertEqual(s, 200, own_doc)
        self.assertTrue(
            all(
                f["tenant_id"] == "demo-tenant"
                for f in own_doc["feedback"]
            )
        )
        self.assertTrue(
            any(f["body"] == "tenant note" for f in own_doc["feedback"])
        )


if __name__ == "__main__":
    unittest.main()
