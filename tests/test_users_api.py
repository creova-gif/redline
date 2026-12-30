"""Recruiter IAM tests — users + sessions (per-person audit identity).

``POST /v1/users`` is tenant-keyed (any tenant key can onboard its own
recruiters); login is open and returns an ``rls_`` bearer resolved via
``GET /v1/auth/session``. The web tier injects that actor as X-Actor so
audit events read ``apikey:{id}/recruiter:{username}``.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from srv.api import bootstrap_key, create_server
from srv.store import MemoryStore


def _req(base, method, path, body=None, key="", session=""):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if key:
        h["X-Api-Key"] = key
    if session:
        h["X-Session"] = session
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=h
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class UsersApiTestCase(unittest.TestCase):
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

    def _make_user(self, username="ada.ops", name="Ada Ops", pw="s3cure-passw0rd"):
        return _req(
            self.base,
            "POST",
            "/v1/users",
            {
                "username": username,
                "display_name": name,
                "password": pw,
            },
            key=self.tenant_key,
        )

    def test_user_create_login_session(self):
        status, user = self._make_user()
        self.assertEqual(status, 201, user)
        self.assertEqual(user["username"], "ada.ops")
        self.assertNotIn("password_hash", user)

        status, login = _req(
            self.base,
            "POST",
            "/v1/auth/login",
            {"username": "ada.ops", "password": "s3cure-passw0rd"},
        )
        self.assertEqual(status, 201, login)
        self.assertTrue(login["token"].startswith("rls_"))
        self.assertEqual(login["user"]["username"], "ada.ops")

        status, doc = _req(
            self.base, "GET", "/v1/auth/session", session=login["token"]
        )
        self.assertEqual(status, 200, doc)
        self.assertEqual(doc["user"]["display_name"], "Ada Ops")

    def test_login_rejects_bad_credentials(self):
        self._make_user(username="grace.ops")
        for pw in ("wrong-password", ""):
            status, _ = _req(
                self.base,
                "POST",
                "/v1/auth/login",
                {"username": "grace.ops", "password": pw},
            )
            self.assertEqual(status, 401, pw)
        status, _ = _req(
            self.base,
            "POST",
            "/v1/auth/login",
            {"username": "nobody", "password": "s3cure-passw0rd"},
        )
        self.assertEqual(status, 401)

    def test_logout_revokes_session(self):
        self._make_user(username="hopper.ops")
        _, login = _req(
            self.base,
            "POST",
            "/v1/auth/login",
            {"username": "hopper.ops", "password": "s3cure-passw0rd"},
        )
        status, _ = _req(
            self.base,
            "POST",
            "/v1/auth/logout",
            {},
            session=login["token"],
        )
        self.assertEqual(status, 200)
        status, _ = _req(
            self.base, "GET", "/v1/auth/session", session=login["token"]
        )
        self.assertEqual(status, 401)

    def test_disabled_user_cannot_login(self):
        self._make_user(username="disabled.ops")
        status, _ = _req(
            self.base,
            "DELETE",
            "/v1/users/disabled.ops",
            key=self.tenant_key,
        )
        self.assertEqual(status, 200)
        status, _ = _req(
            self.base,
            "POST",
            "/v1/auth/login",
            {"username": "disabled.ops", "password": "s3cure-passw0rd"},
        )
        self.assertEqual(status, 401)

    def test_user_validation_and_tenant_isolation(self):
        status, _ = _req(
            self.base,
            "POST",
            "/v1/users",
            {
                "username": "Bad Name",
                "display_name": "x",
                "password": "s3cure-passw0rd",
            },
            key=self.tenant_key,
        )
        self.assertEqual(status, 400)
        status, _ = _req(
            self.base,
            "POST",
            "/v1/users",
            {
                "username": "short.pw",
                "display_name": "x",
                "password": "tiny",
            },
            key=self.tenant_key,
        )
        self.assertEqual(status, 400)
        self._make_user(username="mine.ops")
        status, _ = _req(
            self.base,
            "DELETE",
            "/v1/users/mine.ops",
            key=self.other_key,
        )
        self.assertEqual(status, 404)
        status, body = _req(
            self.base, "GET", "/v1/users", key=self.other_key
        )
        names = [u["username"] for u in body["users"]]
        self.assertNotIn("mine.ops", names)

    def test_user_routes_require_key(self):
        status, _ = _req(self.base, "GET", "/v1/users")
        self.assertEqual(status, 401)
        status, _ = _req(self.base, "POST", "/v1/users", {})
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
