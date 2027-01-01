"""Outcome + calibration API tests (M2->M3, moat: outcome-calibrated
rubrics).

`POST /v1/outcomes` records ATS-reported decisions; `GET
/v1/calibration` runs ee.calibrate over persisted outcomes + engine
reports — both gated on Feature.ATS_CALIBRATION (enterprise tier).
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
from srv.store import MemoryStore

WEB = Path(__file__).resolve().parent.parent / "web"
PROPOSAL_DOC = json.loads((WEB / "public" / "proposal.fixture.json").read_text())
SUBMISSION_DOC = json.loads(
    (WEB / "test" / "fixture.submission.json").read_text()
)

SECRET = "unit-test-calibration-secret"
NOW = "2026-12-25T10:00:00Z"
TENANT_KEY = ""
PLATFORM_KEY = ""


def _license(tier: Tier = Tier.ENTERPRISE, **kw) -> str:
    return issue_license(
        licensee="Test Co",
        tier=tier,
        issued_at="2026-01-01T00:00:00Z",
        expires_at=kw.get("expires_at", "2999-01-01T00:00:00Z"),
        secret=SECRET,
    )


def _req(
    base: str, method: str, path: str, body=None,
    actor="test", license: str = "",
    key: str | None = None,  # None -> TENANT_KEY; "" -> none
):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "X-Actor": actor}
    if license:
        headers["X-License"] = license
    k = TENANT_KEY if key is None else key
    if k:
        headers["X-Api-Key"] = k
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class CalibrationApiTestCase(unittest.TestCase):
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
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def _scored_assessment(self) -> str:
        """Register + assign + submit/score; returns assessment_id."""
        _req(
            self.base,
            "POST",
            "/v1/proposals",
            {"record": PROPOSAL_DOC, "at": "2026-12-25T08:00:00Z"},
            key=PLATFORM_KEY,
        )
        type(self).n += 1
        s, a = _req(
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
        self.assertEqual(s, 201, a)
        sub = dict(SUBMISSION_DOC, assessment_id=a["id"])
        s, rep = _req(self.base, "POST", "/v1/submissions", sub)
        self.assertEqual(s, 201, rep)
        return str(a["id"])

    def _post_outcome(self, aid: str, decision="hired", license="", **kw):
        body = {
            "assessment_id": aid,
            "decision": decision,
            "at": "2026-12-25T15:00:00Z",
            "now": NOW,
        } | kw
        return _req(self.base, "POST", "/v1/outcomes", body,
                    license=license)

    def test_outcome_requires_license(self):
        aid = self._scored_assessment()
        status, err = self._post_outcome(aid)
        self.assertEqual(status, 403, err)

    def test_outcome_startup_tier_denied(self):
        aid = self._scored_assessment()
        status, err = self._post_outcome(aid, license=_license(Tier.STARTUP))
        self.assertEqual(status, 403, err)
        self.assertIn("enterprise", err["error"])

    def test_outcome_unknown_assessment_404(self):
        status, _ = self._post_outcome("asmt_missing", license=_license())
        self.assertEqual(status, 404)

    def test_outcome_bad_decision_400(self):
        aid = self._scored_assessment()
        status, err = self._post_outcome(
            aid, decision="maybe", license=_license()
        )
        self.assertEqual(status, 400, err)

    def test_outcome_tenant_mismatch_403(self):
        aid = self._scored_assessment()
        status, err = self._post_outcome(
            aid, license=_license(), tenant_id="evil-tenant"
        )
        self.assertEqual(status, 403, err)

    def test_outcome_records_and_audits(self):
        aid = self._scored_assessment()
        n_outcomes = len(self.store.outcomes)
        before = len(self.store.audit_events)
        status, doc = self._post_outcome(aid, license=_license())
        self.assertEqual(status, 201, doc)
        self.assertEqual(doc["decision"], "hired")
        # persisted latest-wins per assessment
        self.assertEqual(len(self.store.outcomes), n_outcomes + 1)
        self.assertEqual(
            self.store.outcomes[aid][0].decision.value, "hired"
        )
        # chain-attested attempt
        self.assertEqual(len(self.store.audit_events), before + 1)
        ev = self.store.audit_events[-1]
        self.assertEqual(ev.action, "outcome.recorded")
        self.assertEqual(ev.entity_id, aid)
        # latest write wins on re-record
        status, doc = self._post_outcome(
            aid, license=_license(), decision="rejected"
        )
        self.assertEqual(status, 201)
        self.assertEqual(len(self.store.outcomes), n_outcomes + 1)
        self.assertEqual(
            self.store.outcomes[aid][0].decision.value, "rejected"
        )

    def test_outcome_list_is_tenant_scoped(self):
        aid = self._scored_assessment()
        s, _ = self._post_outcome(aid, license=_license())
        self.assertEqual(s, 201)
        s, doc = _req(self.base, "GET", "/v1/outcomes")
        self.assertEqual(s, 200, doc)
        ours = [
            o["assessment_id"]
            for o in doc["outcomes"]
            if o["assessment_id"] == aid
        ]
        self.assertEqual(ours, [aid])
        self.assertTrue(
            all("decision" in o and "at" in o for o in doc["outcomes"])
        )

    def test_calibration_requires_tag(self):
        status, err = _req(
            self.base, "GET", "/v1/calibration", license=_license()
        )
        self.assertEqual(status, 400, err)
        self.assertIn("tag", err["error"])

    def test_calibration_startup_tier_denied(self):
        status, _ = _req(
            self.base,
            "GET",
            "/v1/calibration?tag=pilot",
            license=_license(Tier.STARTUP),
        )
        self.assertEqual(status, 403)

    def test_calibration_no_license_403(self):
        status, _ = _req(
            self.base, "GET", "/v1/calibration?tag=pilot"
        )
        self.assertEqual(status, 403)

    def test_calibration_separates_decisions(self):
        a_hired = self._scored_assessment()
        a_rejected = self._scored_assessment()
        s, _ = self._post_outcome(a_hired, "hired", license=_license())
        self.assertEqual(s, 201)
        s, _ = self._post_outcome(a_rejected, "rejected", license=_license())
        self.assertEqual(s, 201)
        status, rep = _req(
            self.base,
            "GET",
            "/v1/calibration?tag=pilot&threshold=0.5&now="
            + NOW,
            license=_license(),
        )
        self.assertEqual(status, 200, rep)
        self.assertEqual(rep["type"], "CalibrationReport")
        self.assertEqual(rep["result_tag"], "pilot")
        self.assertEqual(rep["n_outcomes"], 2)
        self.assertEqual(rep["n_matched"], 2)
        # fixture scores 1.0 on all dims → both means 1.0 →
        # threshold predicts HIRED for both → accuracy 0.5
        self.assertEqual(rep["mean_score_hired"], 1.0)
        self.assertEqual(rep["mean_score_rejected"], 1.0)
        self.assertEqual(rep["threshold_accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
