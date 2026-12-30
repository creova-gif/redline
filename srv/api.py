"""Stdlib HTTP API for the redline engine (M2->M3).

Zero third-party deps: ``http.server`` + ``urllib`` test clients. The
engine stays pure — this layer parses wire docs through
``src.schemas.from_dict``, calls the engine, and writes results through
a ``srv.store.Store``. Cross-tenant submission attempts are rejected
before the engine is touched.

Run (memory store):   python -m srv.api --port 8321
Run (postgres):       python -m srv.run_pg --dsn "..." --port 8321
"""
import argparse
import json
import os
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs

from ee.calibration import Decision, Outcome, calibrate
from ee.license import (
    Feature,
    License,
    LicenseError,
    require_feature,
    verify_license,
)
from src.audit import GENESIS_DIGEST, AuditEvent
from src.engine import Engine, EngineError, stable_id
from src.schemas import (
    Candidate,
    Domain,
    ResultTag,
    Role,
    SchemaError,
    Submission,
    from_dict,
    to_dict,
)
from srv.auth import (
    PLATFORM_SCOPE,
    TENANT_SCOPE,
    ApiKey,
    mint_api_key,
    resolve_plaintext,
)
from srv.candidate import (
    invite_doc,
    mint_candidate_token,
    resolve_candidate_token,
)
from srv.feedback import new_feedback
from srv.share import (
    ShareError,
    mint_share_token,
    proof_of_work_doc,
    verify_share_token,
)
from srv.store import MemoryStore, Store
from srv.users import (
    User,
    mint_session,
    mint_user,
    resolve_session,
    valid_username,
    verify_password,
)

RUBRIC_VERSION = "v1"


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _new_events(engine: Engine, since: int) -> tuple[AuditEvent, ...]:
    return tuple(list(engine.audit)[since:])


class _App:
    """Holds engine + store; each handler runs under a lock."""

    def __init__(self, store: Store, secret: str | None = None) -> None:
        self.engine = Engine()
        self.store = store
        # restart durability: rebuild engine state from the store.
        # Corrupt rows break the audit chain / referential checks and
        # fail boot loudly — drifted state is never served.
        state = store.load_state()
        self.engine.hydrate(
            proposals=state.proposals,
            assessments=state.assessments,
            submissions=state.submissions,
            reports=state.reports,
            audit_events=state.audit_events,
        )
        # single deployment secret signs licenses and share tokens in
        # the pilot config (documented; separate secrets land with real
        # provisioning)
        self.secret = secret
        self.lock = threading.Lock()

    # -- operations (called under self.lock) ----------------------------

    def register_proposal(self, doc: dict[str, Any], at: str, actor: str):
        since = len(self.engine.audit)
        prop = self.engine.register_proposal(
            _typed(doc, "FlawedProposal"), at=at, actor=actor
        )
        # audit first: if the entity write fails the chain stays whole
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_proposal(prop)
        return prop

    def assign(
        self, body: dict[str, Any], actor: str, auth_tenant: str
    ):
        for k in ("candidate_id", "role_id",
                  "proposal_id", "assigned_at", "due_at"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        # tenant_id may be omitted — the key pins it; a supplied
        # mismatch still 403s (same posture as candidate_submit)
        if not body.get("tenant_id"):
            body = {**body, "tenant_id": auth_tenant}
        if str(body["tenant_id"]) != auth_tenant:
            raise ApiError(403, "tenant_id does not match API key")
        since = len(self.engine.audit)
        a = self.engine.assign(
            tenant_id=auth_tenant,
            candidate_id=str(body["candidate_id"]),
            role_id=str(body["role_id"]),
            proposal_id=str(body["proposal_id"]),
            assigned_at=str(body["assigned_at"]),
            due_at=str(body["due_at"]),
            actor=actor,
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_assessment(a)
        return a

    def submit_and_score(
        self, doc: dict[str, Any], actor: str, auth_tenant: str
    ):
        sub_in = _typed(doc, "Submission")
        assert isinstance(sub_in, Submission)
        if sub_in.tenant_id != auth_tenant:
            raise ApiError(403, "tenant_id does not match API key")
        since = len(self.engine.audit)
        assessment = self.engine.assessments.get(sub_in.assessment_id)
        if assessment is None or assessment.tenant_id != auth_tenant:
            raise ApiError(404, f"unknown assessment {sub_in.assessment_id}")
        if assessment.tenant_id != sub_in.tenant_id:
            raise ApiError(
                403, "submission tenant does not match assessment tenant"
            )
        sub = self.engine.submit(
            sub_in.assessment_id,
            edits=sub_in.edits,
            comments=sub_in.comments,
            telemetry=sub_in.telemetry,
            submitted_at=sub_in.submitted_at,
            actor=actor,
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_submission(sub)
        self.store.put_assessment(
            self.engine.assessments[sub_in.assessment_id]
        )
        since = len(self.engine.audit)
        report = self.engine.score(
            sub_in.assessment_id,
            rubric_version=RUBRIC_VERSION,
            created_at=sub.submitted_at,
            actor=actor,
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_report(report)
        self.store.put_assessment(
            self.engine.assessments[sub_in.assessment_id]
        )
        return report

    def create_role(
        self, body: dict[str, Any], actor: str, tenant: str
    ) -> Role:
        for k in ("title", "domain"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        at = str(body.get("at", "")) or datetime.now(UTC).isoformat()
        slug = str(body.get("public_slug") or "").strip() or _slugify(
            str(body["title"])
        )
        try:
            role = Role(
                id=str(
                    body.get("id")
                    or stable_id("role", tenant, str(body["title"]), at)
                ),
                tenant_id=tenant,
                title=str(body["title"]),
                domain=Domain(str(body["domain"])),
                public_slug=slug,
            )
        except (SchemaError, ValueError) as e:
            raise ApiError(400, f"invalid role: {e}") from e
        self.store.put_role(role)
        return role

    def create_candidate(
        self, body: dict[str, Any], actor: str, tenant: str
    ) -> Candidate:
        for k in ("external_ref", "display_name"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        at = str(body.get("at", "")) or datetime.now(UTC).isoformat()
        try:
            candidate = Candidate(
                id=str(
                    body.get("id")
                    or stable_id(
                        "cand", tenant, str(body["external_ref"]), at
                    )
                ),
                tenant_id=tenant,
                external_ref=str(body["external_ref"]),
                display_name=str(body["display_name"]),
            )
        except (SchemaError, ValueError) as e:
            raise ApiError(400, f"invalid candidate: {e}") from e
        self.store.put_candidate(candidate)
        return candidate

    @staticmethod
    def _user_doc(user: User) -> dict[str, Any]:
        """Public user shape — password_hash never leaves the store."""
        return {
            "id": user.id,
            "tenant_id": user.tenant_id,
            "username": user.username,
            "display_name": user.display_name,
            "created_at": user.created_at,
            "disabled_at": user.disabled_at,
        }

    def create_user(
        self, body: dict[str, Any], tenant: str
    ) -> dict[str, Any]:
        for k in ("username", "display_name", "password"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        username = str(body["username"])
        if not valid_username(username):
            raise ApiError(
                400,
                "invalid username (2-32 lowercase chars,"
                " digits . _ - allowed)",
            )
        if len(str(body["password"])) < 10:
            raise ApiError(400, "password must be at least 10 chars")
        if self.store.get_user(username) is not None:
            raise ApiError(409, f"username {username} is taken")
        at = str(body.get("at", "")) or datetime.now(UTC).isoformat()
        user = mint_user(
            tenant, username, str(body["display_name"]),
            str(body["password"]), at,
        )
        self.store.put_user(user)
        return self._user_doc(user)

    def disable_user(
        self, username: str, at: str, tenant: str
    ) -> dict[str, Any]:
        user = self.store.get_user(username)
        if user is None or user.tenant_id != tenant:
            raise ApiError(404, f"unknown user {username}")
        self.store.disable_user(username, at)
        return {"username": username, "disabled_at": at}

    def login(
        self, body: dict[str, Any], now: str
    ) -> dict[str, Any]:
        username = str(body.get("username", ""))
        password = str(body.get("password", ""))
        user = self.store.get_user(username)
        if (
            user is None
            or user.disabled_at is not None
            or not verify_password(password, user.password_hash)
        ):
            raise ApiError(401, "invalid credentials")
        token, session = mint_session(user.id, now)
        self.store.put_session(session)
        return {
            "token": token,
            "expires_at": session.expires_at,
            "user": self._user_doc(user),
        }

    def logout(self, plaintext: str, now: str) -> dict[str, Any]:
        session = resolve_session(plaintext, self.store, now)
        if session is not None:
            self.store.revoke_session(session.id, now)
        return {"ok": True}

    def session_user(
        self, plaintext: str, now: str
    ) -> dict[str, Any]:
        session = resolve_session(plaintext, self.store, now)
        if session is None:
            raise ApiError(401, "invalid or expired session")
        user = self.store.get_user_by_id(session.user_id)
        if user is None or user.disabled_at is not None:
            raise ApiError(401, "invalid or expired session")
        return {
            "session_id": session.id,
            "expires_at": session.expires_at,
            "user": self._user_doc(user),
        }

    def _require_feature(
        self, license_token: str, feature: Feature, now: str
    ) -> License:
        if not self.secret:
            raise ApiError(403, "not configured on this deployment")
        try:
            lic = verify_license(license_token, self.secret, now=now)
            return require_feature(lic, feature)
        except LicenseError as e:
            raise ApiError(403, str(e)) from e

    def share_report(
        self, report_id: str, license_token: str, now: str, auth_tenant: str
    ) -> dict[str, Any]:
        if not self.secret:
            raise ApiError(403, "sharing is not configured on this deployment")
        report = self.engine.reports.get(report_id)
        if report is None or report.tenant_id != auth_tenant:
            raise ApiError(404, f"unknown report {report_id}")
        self._require_feature(
            license_token, Feature.PROOF_OF_WORK_PAGES, now
        )
        token = mint_share_token(
            report_id=report_id, issued_at=now, secret=self.secret
        )
        return {
            "token": token,
            "path": f"/proof/{token}",
            "report_id": report_id,
        }

    def public_proof(self, token: str) -> dict[str, Any]:
        try:
            report_id = verify_share_token(token, self.secret or "")
        except ShareError as e:
            raise ApiError(403, str(e)) from e
        report = self.engine.reports.get(report_id)
        if report is None:
            raise ApiError(404, f"unknown report {report_id}")
        ev = next(
            (
                e
                for e in self.engine.audit
                if e.entity_id == report_id and e.action == "assessment.scored"
            ),
            None,
        )
        attestation = (
            {"action": ev.action, "seq": ev.seq, "digest": ev.digest}
            if ev
            else None
        )
        return proof_of_work_doc(report, attestation=attestation)

    def record_outcome(
        self,
        body: dict[str, Any],
        license_token: str,
        now: str,
        actor: str,
        auth_tenant: str,
    ) -> dict[str, Any]:
        assessment_id = str(body.get("assessment_id", ""))
        if not assessment_id:
            raise ApiError(400, "missing assessment_id")
        assessment = self.engine.assessments.get(assessment_id)
        if assessment is None or assessment.tenant_id != auth_tenant:
            raise ApiError(404, f"unknown assessment {assessment_id}")
        self._require_feature(license_token, Feature.ATS_CALIBRATION, now)
        if "tenant_id" in body and str(body["tenant_id"]) != (
            assessment.tenant_id
        ):
            raise ApiError(403, "outcome tenant does not match assessment")
        try:
            decision = Decision(str(body.get("decision", "")))
        except ValueError:
            raise ApiError(
                400,
                "decision must be one of: "
                + ", ".join(d.value for d in Decision),
            ) from None
        at = str(body.get("at", ""))
        try:
            outcome = Outcome(
                assessment_id=assessment_id, decision=decision, at=at
            )
        except SchemaError as e:
            raise ApiError(400, f"invalid outcome: {e}") from e
        # audit-first ordering (ADR-007): the attempt is chained even if
        # the entity write below fails
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=at,
            actor=actor,
            action="outcome.recorded",
            entity_type="Outcome",
            entity_id=assessment_id,
            tenant_id=assessment.tenant_id,
            payload={"decision": decision.value},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_outcome(outcome, assessment.tenant_id)
        return {
            "type": "Outcome",
            "assessment_id": assessment_id,
            "decision": decision.value,
            "at": at,
        }

    def mint_invite(
        self, assessment_id: str, now: str, actor: str, auth_tenant: str
    ) -> dict[str, Any]:
        a = self.engine.assessments.get(assessment_id)
        if a is None or a.tenant_id != auth_tenant:
            raise ApiError(404, f"unknown assessment {assessment_id}")
        plaintext, tok = mint_candidate_token(
            assessment_id, label="", created_at=now
        )
        # audit-first ordering (ADR-007): the mint is chained before
        # the credential write so a failed write can't gap the chain
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=now,
            actor=actor,
            action="invite.minted",
            entity_type="CandidateToken",
            entity_id=tok.id,
            tenant_id=auth_tenant,
            payload={"assessment_id": assessment_id},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_candidate_token(tok)
        return {
            "type": "CandidateInvite",
            "token_id": tok.id,
            "token": plaintext,
            "path": f"/a/{plaintext}",
            "assessment_id": assessment_id,
        }

    def revoke_invite(
        self,
        assessment_id: str,
        token_id: str,
        now: str,
        actor: str,
        auth_tenant: str,
    ) -> dict[str, Any]:
        a = self.engine.assessments.get(assessment_id)
        if a is None or a.tenant_id != auth_tenant:
            raise ApiError(404, f"unknown assessment {assessment_id}")
        if not self.store.revoke_candidate_token(
            token_id, assessment_id, now
        ):
            raise ApiError(404, f"unknown invite {token_id}")
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=now,
            actor=actor,
            action="invite.revoked",
            entity_type="CandidateToken",
            entity_id=token_id,
            tenant_id=auth_tenant,
            payload={"assessment_id": assessment_id},
        )
        self.store.append_audit(_new_events(self.engine, since))
        return {"type": "CandidateInvite", "token_id": token_id,
                "revoked": True}

    def record_feedback(
        self,
        body: dict[str, Any],
        now: str,
        actor: str,
        key: ApiKey | None,
    ) -> dict[str, Any]:
        """Open feedback intake — a tenant key binds the row, but no
        key is required: candidates and visitors hold no credential.
        Chained like every write so receipt is tamper-evident."""
        source = str(body.get("source", "")).strip()
        text = str(body.get("body", "")).strip()
        if not source or not text:
            raise ApiError(400, "feedback requires source and body")
        if len(text) > 4000:
            raise ApiError(400, "feedback body too long (max 4000)")
        tenant_id = (
            key.tenant_id if key and key.scope == TENANT_SCOPE else ""
        )
        fb = new_feedback(
            source=source, body=text, at=now, tenant_id=tenant_id
        )
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=now,
            actor=actor,
            action="feedback.received",
            entity_type="Feedback",
            entity_id=fb.id,
            tenant_id=tenant_id,
            payload={"source": source},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_feedback(fb)
        return {"type": "Feedback", "id": fb.id, "received": True}

    def candidate_invite(self, plaintext: str) -> dict[str, Any]:
        tok = resolve_candidate_token(plaintext, self.store)
        if tok is None:
            raise ApiError(404, "unknown or expired invite")
        a = self.engine.assessments.get(tok.assessment_id)
        if a is None:
            raise ApiError(404, "unknown or expired invite")
        proposal = self.engine.proposals.get(a.proposal_id)
        if proposal is None:
            raise ApiError(404, "unknown or expired invite")
        return invite_doc(a, proposal)

    def candidate_submit(
        self, plaintext: str, doc: dict[str, Any]
    ) -> dict[str, Any]:
        tok = resolve_candidate_token(plaintext, self.store)
        if tok is None:
            raise ApiError(403, "unknown or revoked invite")
        a = self.engine.assessments.get(tok.assessment_id)
        if a is None:
            raise ApiError(404, "unknown or expired invite")
        # deadline enforcement lives at ingest on server wall-clock —
        # a candidate-declared submitted_at could be backdated. The
        # tenant-keyed submit path stays unenforced: accepting a late
        # candidate is employer discretion, and the chain records the
        # declared timestamp honestly either way.
        try:
            due = datetime.fromisoformat(a.due_at)
        except ValueError:
            due = None
        if due is not None:
            if due.tzinfo is None:
                due = due.replace(tzinfo=UTC)
            if datetime.now(UTC) > due:
                raise ApiError(409, "invite past due")
        # the redacted invite doc never exposes tenant_id, so the
        # server injects it — the token already pins the tenant. A
        # supplied value must still match.
        if not doc.get("tenant_id"):
            doc = {**doc, "tenant_id": a.tenant_id}
        sub_in = _typed(doc, "Submission")
        assert isinstance(sub_in, Submission)
        if sub_in.assessment_id != tok.assessment_id:
            raise ApiError(
                403, "invite token is bound to a different assessment"
            )
        if sub_in.tenant_id != a.tenant_id:
            raise ApiError(403, "tenant_id does not match invite")
        report = self.submit_and_score(
            doc, actor=f"candidate:{tok.id}", auth_tenant=a.tenant_id
        )
        sub_id = next(
            s.id
            for s in self.engine.submissions.values()
            if s.assessment_id == tok.assessment_id
        )
        head = self.engine.audit.head
        assert head is not None  # submit+score just chained two events
        # candidates get acceptance + chain attestation — never the
        # score report itself (that is the employer's artifact)
        return {
            "type": "SubmissionAccepted",
            "submission_id": sub_id,
            "assessment_id": tok.assessment_id,
            "attestation": {
                "action": head.action,
                "seq": head.seq,
                "digest": head.digest,
            },
            "report_id": report.id,
        }

    def audit_verify(self, tenant_id: str) -> dict[str, Any]:
        """Partner-facing chain check. Returns the tenant's own events
        verbatim — digest + prev_digest included — so a partner can
        re-walk the hashes client-side and prove their slice was not
        tampered with. The global head is a notarizable anchor:
        pinning it externally binds the entire shared chain. The
        server also re-verifies the full chain and reports it.
        Platform keys never reach here (they hold no tenant data)."""
        events = self.engine.audit
        head = events.head
        return {
            "type": "AuditVerify",
            "verified": events.verify(),
            "chain_length": len(events),
            "genesis": GENESIS_DIGEST,
            "head": (
                {"seq": head.seq, "at": head.at, "digest": head.digest}
                if head
                else None
            ),
            "events": [
                e.body() | {"digest": e.digest}
                for e in events
                if e.tenant_id == tenant_id
            ],
        }

    def calibration(
        self,
        params: dict[str, list[str]],
        license_token: str,
        now: str,
        auth_tenant: str,
    ) -> dict[str, Any]:
        lic = self._require_feature(
            license_token, Feature.ATS_CALIBRATION, now
        )
        tag_raw = params.get("tag", [""])[0]
        try:
            tag = ResultTag(tag_raw)
        except ValueError:
            raise ApiError(
                400,
                "tag (result_tag) is required and must be one of: "
                + ", ".join(t.value for t in ResultTag),
            ) from None
        try:
            threshold = float(params.get("threshold", ["0.5"])[0])
        except ValueError:
            raise ApiError(400, "threshold must be a float") from None
        try:
            rep = calibrate(
                (
                    r
                    for r in self.engine.reports.values()
                    if r.tenant_id == auth_tenant
                ),
                self.store.list_outcomes(auth_tenant),
                lic,
                result_tag=tag,
                threshold=threshold,
            )
        except SchemaError as e:
            raise ApiError(400, str(e)) from e
        return {
            "type": "CalibrationReport",
            "result_tag": rep.result_tag.value,
            "n_outcomes": rep.n_outcomes,
            "n_matched": rep.n_matched,
            "mean_score_hired": rep.mean_score_hired,
            "mean_score_rejected": rep.mean_score_rejected,
            "threshold": rep.threshold,
            "threshold_accuracy": rep.threshold_accuracy,
        }


def _slugify(text: str) -> str:
    slug = "".join(
        c.lower() if c.isalnum() else "-" for c in text.strip()
    )
    slug = "-".join(part for part in slug.split("-") if part)
    return slug or "role"


def _typed(doc: dict[str, Any], type_name: str):
    try:
        obj = from_dict(doc)
    except (SchemaError, KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"invalid {type_name} document: {e}") from e
    if type(obj).__name__ != type_name:
        raise ApiError(
            400, f"expected {type_name} document, got {type(obj).__name__}"
        )
    return obj


def _require_tenant_key(key: ApiKey | None) -> ApiKey:
    """Every /v1 route below this point needs a tenant-scoped key."""
    if key is None:
        raise ApiError(401, "missing or invalid API key")
    if key.scope != TENANT_SCOPE:
        raise ApiError(403, "tenant API key required")
    return key


def _routes(
    app: _App,
    method: str,
    path: str,
    query: dict[str, list[str]],
    body: dict[str, Any] | None,
    key: ApiKey | None,
    actor: str,
    license_token: str,
    session_token: str,
):
    # -- open routes: health probe, capability tokens, invites --------
    if method == "GET" and path == "/healthz":
        head = app.engine.audit.head
        return 200, {"ok": True, "audit_head": head.digest if head else None}
    if method == "GET" and path.startswith("/v1/share/"):
        return 200, app.public_proof(path.rsplit("/", 1)[-1])
    # candidate invite flow: the rlc_ token is the whole credential —
    # it pins one assessment and needs no API key (ADR-012)
    if path.startswith("/v1/invite/"):
        parts = path.split("/")  # "", v1, invite, token[, submit]
        token = parts[3]
        if method == "GET" and len(parts) == 4:
            return 200, app.candidate_invite(token)
        if method == "POST" and len(parts) == 5 and parts[4] == "submit":
            assert body is not None
            return 201, app.candidate_submit(token, body)

    # -- open feedback intake (pilot channel): no key required; a
    # tenant key on the request binds the row to that tenant ----------
    if method == "POST" and path == "/v1/feedback":
        assert body is not None
        now = str(body.get("at", "")) or datetime.now(UTC).isoformat()
        return 201, app.record_feedback(body, now, actor, key)
    if method == "GET" and path == "/v1/feedback":
        if key is None:
            raise ApiError(401, "missing or invalid API key")
        scope = (
            None if key.scope == PLATFORM_SCOPE else key.tenant_id
        )
        return 200, {
            "feedback": [
                to_dict(f) for f in app.store.list_feedback(scope)
            ]
        }

    # -- recruiter auth: open login/logout/session-resolve — the rls_
    # session bearer is the whole credential (web tier holds it in an
    # HttpOnly cookie and injects X-Actor from it) -------------------
    if method == "POST" and path == "/v1/auth/login":
        assert body is not None
        now = str(body.get("at", "")) or datetime.now(UTC).isoformat()
        return 201, app.login(body, now)
    if method == "POST" and path == "/v1/auth/logout":
        token = str((body or {}).get("token", "")) or session_token
        now = (
            str((body or {}).get("at", ""))
            or datetime.now(UTC).isoformat()
        )
        return 200, app.logout(token, now)
    if method == "GET" and path == "/v1/auth/session":
        now = query.get("now", [""])[0] or datetime.now(UTC).isoformat()
        return 200, app.session_user(session_token, now)

    # -- shared proposal library: read by any valid key ---------------
    # tenants browse it to assign; platform administers it. Flaws are
    # included — the employer is the assessment's audience, never the
    # candidate (candidate docs are redacted upstream).
    if method == "GET" and path.startswith("/v1/proposals"):
        if key is None:
            raise ApiError(401, "missing or invalid API key")
        if path == "/v1/proposals":
            return 200, {
                "proposals": [
                    to_dict(p) for p in app.engine.proposals.values()
                ]
            }
        pid = path.rsplit("/", 1)[-1]
        p = app.engine.proposals.get(pid)
        if p is None:
            raise ApiError(404, f"unknown proposal {pid}")
        return 200, to_dict(p)

    # -- platform scope: proposal-library administration --------------
    if method == "POST" and path == "/v1/proposals":
        if key is None:
            raise ApiError(401, "missing or invalid API key")
        if key.scope != PLATFORM_SCOPE:
            raise ApiError(403, "platform API key required")
        assert body is not None
        record = body.get("record", body)
        at = body.get("at")
        if not isinstance(record, dict) or not isinstance(at, str) or not at:
            raise ApiError(
                400, "expected {\"record\": <FlawedProposal>, \"at\": <iso8601>}"
            )
        prop = app.register_proposal(record, at=at, actor=actor)
        return 201, to_dict(prop)

    # -- tenant scope: every remaining /v1 route ----------------------
    key = _require_tenant_key(key)
    tenant = key.tenant_id
    if method == "POST" and path.endswith("/invite") and path.startswith(
        "/v1/assessments/"
    ):
        assert body is not None
        aid = path.split("/")[3]
        now = str(body.get("now", "")) or datetime.now(UTC).isoformat()
        return 201, app.mint_invite(aid, now, actor, tenant)
    if method == "DELETE" and path.startswith("/v1/assessments/"):
        parts = path.split("/")  # "", v1, assessments, aid, invite, tid
        if len(parts) == 6 and parts[4] == "invite":
            now = query.get("now", [""])[0] or datetime.now(UTC).isoformat()
            return 200, app.revoke_invite(
                parts[3], parts[5], now, actor, tenant
            )
    if method == "GET" and path == "/v1/assessments":
        return 200, {
            "assessments": [
                to_dict(a)
                for a in app.engine.assessments.values()
                if a.tenant_id == tenant
            ]
        }
    if method == "GET" and path.startswith("/v1/assessments/"):
        aid = path.rsplit("/", 1)[-1]
        a = app.engine.assessments.get(aid)
        if a is None or a.tenant_id != tenant:
            raise ApiError(404, f"unknown assessment {aid}")
        return 200, to_dict(a)
    if method == "GET" and path == "/v1/reports":
        return 200, {
            "reports": [
                to_dict(r)
                for r in app.engine.reports.values()
                if r.tenant_id == tenant
            ]
        }
    if method == "GET" and path == "/v1/outcomes":
        return 200, {
            "outcomes": [
                to_dict(o) for o in app.store.list_outcomes(tenant)
            ]
        }
    if method == "GET" and path.startswith("/v1/reports/"):
        rid = path.rsplit("/", 1)[-1]
        r = app.engine.reports.get(rid)
        if r is None or r.tenant_id != tenant:
            raise ApiError(404, f"unknown report {rid}")
        return 200, to_dict(r)
    if method == "POST" and path.endswith("/share") and path.startswith(
        "/v1/reports/"
    ):
        assert body is not None
        rid = path.split("/")[3]
        license_token = str(body.get("license", ""))
        if not license_token:
            raise ApiError(400, "missing license token")
        now = str(body.get("now", "")) or datetime.now(UTC).isoformat()
        return 201, app.share_report(rid, license_token, now, tenant)
    if method == "POST" and path == "/v1/outcomes":
        assert body is not None
        token = license_token or str(body.get("license", ""))
        now = str(body.get("now", "")) or datetime.now(UTC).isoformat()
        return 201, app.record_outcome(body, token, now, actor, tenant)
    if method == "GET" and path == "/v1/calibration":
        now = query.get("now", [""])[0] or datetime.now(UTC).isoformat()
        return 200, app.calibration(query, license_token, now, tenant)
    if method == "GET" and path == "/v1/audit":
        return 200, app.audit_verify(tenant)
    if method == "GET" and path == "/v1/roles":
        return 200, {
            "roles": [to_dict(r) for r in app.store.list_roles(tenant)]
        }
    if method == "POST" and path == "/v1/roles":
        assert body is not None
        return 201, to_dict(app.create_role(body, actor, tenant))
    if method == "GET" and path == "/v1/candidates":
        return 200, {
            "candidates": [
                to_dict(c) for c in app.store.list_candidates(tenant)
            ]
        }
    if method == "POST" and path == "/v1/candidates":
        assert body is not None
        return 201, to_dict(app.create_candidate(body, actor, tenant))
    if method == "GET" and path == "/v1/users":
        return 200, {
            "users": [
                app._user_doc(u) for u in app.store.list_users(tenant)
            ]
        }
    if method == "POST" and path == "/v1/users":
        assert body is not None
        return 201, app.create_user(body, tenant)
    if method == "DELETE" and path.startswith("/v1/users/"):
        username = path.rsplit("/", 1)[-1]
        now = query.get("now", [""])[0] or datetime.now(UTC).isoformat()
        return 200, app.disable_user(username, now, tenant)
    if method == "POST" and path == "/v1/assessments":
        assert body is not None
        return 201, to_dict(app.assign(body, actor, tenant))
    if method == "POST" and path == "/v1/submissions":
        assert body is not None
        return 201, to_dict(app.submit_and_score(body, actor, tenant))
    raise ApiError(404, f"{method} {path}")


def make_handler(app: _App):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _reply(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _dispatch(self, method: str) -> None:
            key = resolve_plaintext(
                self.headers.get("X-Api-Key", ""), app.store
            )
            # audit actor derives from the credential — X-Actor stays
            # self-asserted context, never identity
            actor = f"apikey:{key.id}" if key else "api:anonymous"
            x_actor = self.headers.get("X-Actor", "")
            if key and x_actor:
                actor += f"/{x_actor}"
            license_token = self.headers.get("X-License", "")
            session_token = self.headers.get("X-Session", "")
            path, _, qs = self.path.partition("?")
            query = parse_qs(qs)
            body: dict[str, Any] | None = None
            try:
                if method == "POST":
                    n = int(self.headers.get("Content-Length", 0))
                    raw = self.rfile.read(n) if n else b"{}"
                    body = json.loads(raw.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ApiError(400, "request body must be a JSON object")
                with app.lock:
                    status, payload = _routes(
                        app, method, path, query, body, key,
                        actor, license_token, session_token,
                    )
            except json.JSONDecodeError as e:
                status, payload = 400, {"error": f"bad JSON: {e}"}
            except ApiError as e:
                status, payload = e.status, {"error": str(e)}
            except EngineError as e:
                status, payload = 409, {"error": str(e)}
            # request boundary: store failures (FK, conn) must map to a
            # JSON 500, never a dropped connection
            except Exception as e:  # noqa: BLE001
                status, payload = 500, {"error": f"internal: {e}"}
            self._reply(status, payload)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def do_DELETE(self) -> None:
            self._dispatch("DELETE")

        def log_message(self, fmt: str, *args: Any) -> None:
            pass

    return Handler


def create_server(
    store: Store | None = None,
    host: str = "127.0.0.1",
    port: int = 8321,
    secret: str | None = None,
) -> ThreadingHTTPServer:
    app = _App(store or MemoryStore(), secret=secret)
    return ThreadingHTTPServer((host, port), make_handler(app))


def bootstrap_key(
    store: Store, spec: str
) -> tuple[str, ApiKey]:
    """Seed a dev key into a store. ``spec``: ``tenant:<id>`` or
    ``platform``. Returns ``(plaintext, ApiKey)`` — dev convenience
    only; production keys come from ``srv.provision``."""
    if spec == "platform":
        tenant, scope = "", PLATFORM_SCOPE
    elif spec.startswith("tenant:"):
        tenant, scope = spec.split(":", 1)[1], TENANT_SCOPE
    else:
        raise ValueError("bootstrap spec must be 'platform' or 'tenant:<id>'")
    plaintext, key = mint_api_key(
        tenant_id=tenant,
        label=f"dev bootstrap ({spec})",
        created_at=datetime.now(UTC).isoformat(),
        scope=scope,
    )
    store.put_api_key(key)
    return plaintext, key


def main() -> None:
    parser = argparse.ArgumentParser(description="redline API (memory store)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8321)
    parser.add_argument(
        "--secret",
        default=os.environ.get("REDLINE_API_SECRET"),
        help="signing secret for licenses + share tokens (env: "
        "REDLINE_API_SECRET)",
    )
    parser.add_argument(
        "--bootstrap",
        action="append",
        default=[],
        metavar="SPEC",
        help="seed a dev API key: 'tenant:<id>' or 'platform'"
        " (repeatable; plaintext printed once)",
    )
    args = parser.parse_args()
    store = MemoryStore()
    for spec in args.bootstrap:
        plaintext, key = bootstrap_key(store, spec)
        print(f"bootstrap {key.scope} key {key.id}: {plaintext}")
    httpd = create_server(
        store, host=args.host, port=args.port, secret=args.secret
    )
    print(f"redline api listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
