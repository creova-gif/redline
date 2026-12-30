"""Postgres-backed Store per db/schema.sql (M2->M3).

Optional dependency: ``psycopg`` is imported at module top — this module
is only loaded by ``srv.run_pg`` and driver-gated tests, keeping
``srv.api`` and the core importable with zero third-party packages.

Org rows (tenants/roles/candidates) are provisioning data seeded via
``db/seed_demo.sql``; FK violations surface as psycopg errors which the
API layer maps to JSON 500 (never a dropped connection).
"""
import time
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from ee.calibration import Decision, Outcome
from src.audit import AuditEvent
from src.schemas import (
    Assessment,
    AssessmentStatus,
    Candidate,
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    Role,
    RubricDimension,
    RubricScore,
    ScoreReport,
    Severity,
    Span,
    Submission,
    TelemetryEvent,
    TelemetryKind,
    Tenant,
)
from srv.auth import ApiKey
from srv.candidate import CandidateToken
from srv.feedback import Feedback
from srv.store import Store, StoredState
from srv.users import Session, User

_CONNECT_KW: dict[str, Any] = {
    "autocommit": True,
    "keepalives": 1,
    "keepalives_idle": 60,
    "keepalives_interval": 10,
    "keepalives_count": 5,
}


def connect(dsn: str) -> "PostgresStore":
    """Open a PostgresStore against ``dsn``."""
    return PostgresStore(psycopg.connect(dsn, **_CONNECT_KW), dsn)


class PostgresStore(Store):
    """INSERT-per-record write-through; child tables carry ordinals."""

    def __init__(self, conn: Any, dsn: str | None = None) -> None:
        self._dsn = dsn
        self._conn_obj = conn

    @property
    def _conn(self) -> Any:
        conn = self._conn_obj
        if self._dsn is not None and (
            getattr(conn, "closed", False) or getattr(conn, "broken", False)
        ):
            conn = self._reconnect()
            self._conn_obj = conn
        return conn

    def _reconnect(self) -> Any:
        assert self._dsn is not None
        last: Exception | None = None
        for _ in range(4):
            try:
                return psycopg.connect(self._dsn, **_CONNECT_KW)
            except psycopg.OperationalError as e:
                last = e
                time.sleep(1.5)
        raise last  # type: ignore[misc]

    def put_proposal(self, p: FlawedProposal) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO flawed_proposals"
                " (id, library_key, version, domain, title, body, result_tag)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (p.id, p.library_key, p.version, p.domain.value,
                 p.title, p.body, p.result_tag.value),
            )
            cur.executemany(
                "INSERT INTO planted_flaws"
                " (id, proposal_id, ordinal, kind, severity, anchor_start,"
                "  anchor_end, description, ground_truth_fix)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (proposal_id, id) DO NOTHING",
                [
                    (f.id, p.id, i, f.kind.value, f.severity.value,
                     f.anchor.start, f.anchor.end, f.description,
                     f.ground_truth_fix)
                    for i, f in enumerate(p.flaws)
                ],
            )

    def put_assessment(self, a: Assessment) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO assessments"
                " (id, tenant_id, candidate_id, role_id, proposal_id,"
                "  status, assigned_at, due_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status",
                (a.id, a.tenant_id, a.candidate_id, a.role_id, a.proposal_id,
                 a.status.value, a.assigned_at, a.due_at),
            )

    def put_submission(self, s: Submission) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO submissions"
                " (id, tenant_id, assessment_id, submitted_at)"
                " VALUES (%s, %s, %s, %s)",
                (s.id, s.tenant_id, s.assessment_id, s.submitted_at),
            )
            cur.executemany(
                "INSERT INTO edits"
                " (submission_id, ordinal, kind, anchor_start, anchor_end,"
                "  before_text, after_text, at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (s.id, i, e.kind.value, e.anchor.start, e.anchor.end,
                     e.before, e.after, e.at)
                    for i, e in enumerate(s.edits)
                ],
            )
            cur.executemany(
                "INSERT INTO comments"
                " (submission_id, ordinal, anchor_start, anchor_end, text, at)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (s.id, i, c.anchor.start, c.anchor.end, c.text, c.at)
                    for i, c in enumerate(s.comments)
                ],
            )
            cur.executemany(
                "INSERT INTO telemetry_events"
                " (submission_id, ordinal, kind, at, payload_hash)"
                " VALUES (%s, %s, %s, %s, %s)",
                [
                    (s.id, i, t.kind.value, t.at, t.payload_hash)
                    for i, t in enumerate(s.telemetry)
                ],
            )

    def put_report(self, r: ScoreReport) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO score_reports"
                " (id, tenant_id, assessment_id, rubric_version, result_tag,"
                "  created_at)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (r.id, r.tenant_id, r.assessment_id, r.rubric_version,
                 r.result_tag.value, r.created_at),
            )
            cur.executemany(
                "INSERT INTO rubric_scores"
                " (report_id, ordinal, dimension, score, max_score, evidence)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (r.id, i, sc.dimension.value, sc.score, sc.max_score,
                     Jsonb(list(sc.evidence)))
                    for i, sc in enumerate(r.scores)
                ],
            )

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None:
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO audit_events"
                " (seq, at, actor, action, entity_type, entity_id, tenant_id,"
                "  payload, prev_digest, digest)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (e.seq, e.at, e.actor, e.action, e.entity_type,
                     e.entity_id, e.tenant_id, Jsonb(dict(e.payload)),
                     e.prev_digest, e.digest)
                    for e in events
                ],
            )

    def put_outcome(self, o: Outcome, tenant_id: str) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO outcomes (assessment_id, tenant_id, decision, at)"
                " VALUES (%s, %s, %s, %s)"
                " ON CONFLICT (assessment_id) DO UPDATE SET"
                " decision = EXCLUDED.decision, at = EXCLUDED.at",
                (o.assessment_id, tenant_id, o.decision.value, o.at),
            )

    def list_outcomes(self, tenant_id: str) -> tuple[Outcome, ...]:
        with self._conn.cursor() as cur:
            return tuple(
                Outcome(
                    assessment_id=r[0], decision=Decision(r[1]), at=r[2]
                )
                for r in cur.execute(
                    "SELECT assessment_id, decision, at"
                    " FROM outcomes WHERE tenant_id = %s"
                    " ORDER BY assessment_id",
                    (tenant_id,),
                ).fetchall()
            )

    def put_api_key(self, key: ApiKey) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO api_keys"
                " (id, tenant_id, scope, key_hash, label, created_at, revoked_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (
                    key.id,
                    key.tenant_id or None,
                    key.scope,
                    key.key_hash,
                    key.label,
                    key.created_at,
                    key.revoked_at,
                ),
            )

    def resolve_api_key(self, key_hash: str) -> ApiKey | None:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "SELECT id, tenant_id, scope, key_hash, label,"
                " created_at, revoked_at"
                " FROM api_keys WHERE key_hash = %s",
                (key_hash,),
            ).fetchone()
        if row is None:
            return None
        return ApiKey(
            id=row[0],
            tenant_id=row[1] or "",
            scope=row[2],
            key_hash=row[3],
            label=row[4],
            created_at=row[5],
            revoked_at=row[6],
        )

    def revoke_api_key(self, key_id: str, at: str) -> bool:
        with self._conn.cursor() as cur:
            return bool(cur.execute(
                "UPDATE api_keys SET revoked_at = %s"
                " WHERE id = %s AND revoked_at IS NULL",
                (at, key_id),
            ).rowcount)

    def put_candidate_token(self, token: CandidateToken) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO candidate_tokens"
                " (id, assessment_id, token_hash, label, created_at,"
                " revoked_at)"
                " VALUES (%s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (
                    token.id,
                    token.assessment_id,
                    token.token_hash,
                    token.label,
                    token.created_at,
                    token.revoked_at,
                ),
            )

    def resolve_candidate_token(
        self, token_hash: str
    ) -> CandidateToken | None:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "SELECT id, assessment_id, token_hash, label,"
                " created_at, revoked_at"
                " FROM candidate_tokens WHERE token_hash = %s",
                (token_hash,),
            ).fetchone()
        if row is None:
            return None
        return CandidateToken(
            id=row[0],
            assessment_id=row[1],
            token_hash=row[2],
            label=row[3],
            created_at=row[4],
            revoked_at=row[5],
        )

    def revoke_candidate_token(
        self, token_id: str, assessment_id: str, at: str
    ) -> bool:
        with self._conn.cursor() as cur:
            return bool(cur.execute(
                "UPDATE candidate_tokens SET revoked_at = %s"
                " WHERE id = %s AND assessment_id = %s"
                " AND revoked_at IS NULL",
                (at, token_id, assessment_id),
            ).rowcount)

    def put_tenant(self, tenant: Tenant) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tenants (id, slug, display_name, created_at)"
                " VALUES (%s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
                (tenant.id, tenant.slug, tenant.display_name,
                 tenant.created_at),
            )

    def put_role(self, role: Role) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO roles (id, tenant_id, title, domain, public_slug)"
                " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
                (role.id, role.tenant_id, role.title, role.domain.value,
                 role.public_slug),
            )

    def list_roles(self, tenant_id: str) -> tuple[Role, ...]:
        with self._conn.cursor() as cur:
            return tuple(
                Role(
                    id=r[0], tenant_id=r[1], title=r[2],
                    domain=Domain(r[3]), public_slug=r[4],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, title, domain, public_slug"
                    " FROM roles WHERE tenant_id = %s ORDER BY title",
                    (tenant_id,),
                ).fetchall()
            )

    def put_candidate(self, candidate: Candidate) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO candidates (id, tenant_id, external_ref,"
                " display_name) VALUES (%s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (candidate.id, candidate.tenant_id, candidate.external_ref,
                 candidate.display_name),
            )

    def list_candidates(
        self, tenant_id: str
    ) -> tuple[Candidate, ...]:
        with self._conn.cursor() as cur:
            return tuple(
                Candidate(
                    id=r[0], tenant_id=r[1], external_ref=r[2],
                    display_name=r[3],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, external_ref, display_name"
                    " FROM candidates WHERE tenant_id = %s"
                    " ORDER BY display_name",
                    (tenant_id,),
                ).fetchall()
            )

    def put_feedback(self, feedback: Feedback) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO feedback (id, tenant_id, source, body, at)"
                " VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (
                    feedback.id,
                    feedback.tenant_id,
                    feedback.source,
                    feedback.body,
                    feedback.at,
                ),
            )

    def list_feedback(
        self, tenant_id: str | None = None
    ) -> tuple[Feedback, ...]:
        with self._conn.cursor() as cur:
            if tenant_id is None:
                rows = cur.execute(
                    "SELECT id, tenant_id, source, body, at"
                    " FROM feedback ORDER BY at, id"
                ).fetchall()
            else:
                rows = cur.execute(
                    "SELECT id, tenant_id, source, body, at"
                    " FROM feedback WHERE tenant_id = %s ORDER BY at, id",
                    (tenant_id,),
                ).fetchall()
            return tuple(
                Feedback(
                    id=r[0], tenant_id=r[1], source=r[2],
                    body=r[3], at=r[4],
                )
                for r in rows
            )

    def put_user(self, user: User) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users"
                " (id, tenant_id, username, display_name, password_hash,"
                " created_at, disabled_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    user.id, user.tenant_id, user.username,
                    user.display_name, user.password_hash,
                    user.created_at, user.disabled_at,
                ),
            )

    def get_user(self, username: str) -> User | None:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "SELECT id, tenant_id, username, display_name,"
                " password_hash, created_at, disabled_at"
                " FROM users WHERE username = %s",
                (username,),
            ).fetchone()
            if row is None:
                return None
            return User(
                id=row[0], tenant_id=row[1], username=row[2],
                display_name=row[3], password_hash=row[4],
                created_at=row[5], disabled_at=row[6],
            )

    def get_user_by_id(self, user_id: str) -> User | None:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "SELECT id, tenant_id, username, display_name,"
                " password_hash, created_at, disabled_at"
                " FROM users WHERE id = %s",
                (user_id,),
            ).fetchone()
            if row is None:
                return None
            return User(
                id=row[0], tenant_id=row[1], username=row[2],
                display_name=row[3], password_hash=row[4],
                created_at=row[5], disabled_at=row[6],
            )

    def list_users(self, tenant_id: str) -> tuple[User, ...]:
        with self._conn.cursor() as cur:
            rows = cur.execute(
                "SELECT id, tenant_id, username, display_name,"
                " password_hash, created_at, disabled_at"
                " FROM users WHERE tenant_id = %s"
                " ORDER BY created_at, id",
                (tenant_id,),
            ).fetchall()
            return tuple(
                User(
                    id=r[0], tenant_id=r[1], username=r[2],
                    display_name=r[3], password_hash=r[4],
                    created_at=r[5], disabled_at=r[6],
                )
                for r in rows
            )

    def disable_user(self, username: str, at: str) -> bool:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "UPDATE users SET disabled_at = %s"
                " WHERE username = %s AND disabled_at IS NULL"
                " RETURNING id",
                (at, username),
            ).fetchone()
            return row is not None

    def put_session(self, session: Session) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO user_sessions"
                " (id, user_id, token_hash, created_at, expires_at,"
                " revoked_at)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    session.id, session.user_id, session.token_hash,
                    session.created_at, session.expires_at,
                    session.revoked_at,
                ),
            )

    def resolve_session_token(self, token_hash: str) -> Session | None:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "SELECT id, user_id, token_hash, created_at,"
                " expires_at, revoked_at"
                " FROM user_sessions WHERE token_hash = %s",
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            return Session(
                id=row[0], user_id=row[1], token_hash=row[2],
                created_at=row[3], expires_at=row[4], revoked_at=row[5],
            )

    def revoke_session(self, session_id: str, at: str) -> bool:
        with self._conn.cursor() as cur:
            row = cur.execute(
                "UPDATE user_sessions SET revoked_at = %s"
                " WHERE id = %s AND revoked_at IS NULL"
                " RETURNING id",
                (at, session_id),
            ).fetchone()
            return row is not None

    def apply_schema(self, ddl: str) -> None:
        """Apply DDL text (e.g. contents of db/schema.sql)."""
        self._conn.execute(ddl)

    def load_state(self) -> StoredState:
        """Rebuild all engine state from rows (restart durability)."""
        with self._conn.cursor() as cur:
            flaws: dict[str, list[PlantedFlaw]] = {}
            for r in cur.execute(
                "SELECT proposal_id, id, kind, severity, anchor_start,"
                " anchor_end, description, ground_truth_fix"
                " FROM planted_flaws ORDER BY proposal_id, ordinal"
            ).fetchall():
                flaws.setdefault(r[0], []).append(
                    PlantedFlaw(
                        id=r[1],
                        kind=FlawKind(r[2]),
                        severity=Severity(r[3]),
                        anchor=Span(r[4], r[5]),
                        description=r[6],
                        ground_truth_fix=r[7],
                    )
                )
            proposals = tuple(
                FlawedProposal(
                    id=r[0],
                    library_key=r[1],
                    version=r[2],
                    domain=Domain(r[3]),
                    title=r[4],
                    body=r[5],
                    flaws=tuple(flaws.get(r[0], ())),
                    result_tag=ResultTag(r[6]),
                )
                for r in cur.execute(
                    "SELECT id, library_key, version, domain, title, body,"
                    " result_tag FROM flawed_proposals ORDER BY id"
                ).fetchall()
            )
            assessments = tuple(
                Assessment(
                    id=r[0],
                    tenant_id=r[1],
                    candidate_id=r[2],
                    role_id=r[3],
                    proposal_id=r[4],
                    status=AssessmentStatus(r[5]),
                    assigned_at=r[6],
                    due_at=r[7],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, candidate_id, role_id, proposal_id,"
                    " status, assigned_at, due_at FROM assessments ORDER BY id"
                ).fetchall()
            )
            edits: dict[str, list[Edit]] = {}
            for r in cur.execute(
                "SELECT submission_id, kind, anchor_start, anchor_end,"
                " before_text, after_text, at"
                " FROM edits ORDER BY submission_id, ordinal"
            ).fetchall():
                edits.setdefault(r[0], []).append(
                    Edit(
                        kind=EditKind(r[1]),
                        anchor=Span(r[2], r[3]),
                        before=r[4],
                        after=r[5],
                        at=r[6],
                    )
                )
            comments: dict[str, list[Comment]] = {}
            for r in cur.execute(
                "SELECT submission_id, anchor_start, anchor_end, text, at"
                " FROM comments ORDER BY submission_id, ordinal"
            ).fetchall():
                comments.setdefault(r[0], []).append(
                    Comment(anchor=Span(r[1], r[2]), text=r[3], at=r[4])
                )
            telemetry: dict[str, list[TelemetryEvent]] = {}
            for r in cur.execute(
                "SELECT submission_id, kind, at, payload_hash"
                " FROM telemetry_events ORDER BY submission_id, ordinal"
            ).fetchall():
                telemetry.setdefault(r[0], []).append(
                    TelemetryEvent(
                        kind=TelemetryKind(r[1]), at=r[2], payload_hash=r[3]
                    )
                )
            submissions = tuple(
                Submission(
                    id=r[0],
                    tenant_id=r[1],
                    assessment_id=r[2],
                    submitted_at=r[3],
                    edits=tuple(edits.get(r[0], ())),
                    comments=tuple(comments.get(r[0], ())),
                    telemetry=tuple(telemetry.get(r[0], ())),
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, assessment_id, submitted_at"
                    " FROM submissions ORDER BY id"
                ).fetchall()
            )
            scores: dict[str, list[RubricScore]] = {}
            for r in cur.execute(
                "SELECT report_id, dimension, score, max_score, evidence"
                " FROM rubric_scores ORDER BY report_id, ordinal"
            ).fetchall():
                scores.setdefault(r[0], []).append(
                    RubricScore(
                        dimension=RubricDimension(r[1]),
                        score=r[2],
                        max_score=r[3],
                        evidence=tuple(r[4]),
                    )
                )
            reports = tuple(
                ScoreReport(
                    id=r[0],
                    tenant_id=r[1],
                    assessment_id=r[2],
                    rubric_version=r[3],
                    scores=tuple(scores.get(r[0], ())),
                    result_tag=ResultTag(r[4]),
                    created_at=r[5],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, assessment_id, rubric_version,"
                    " result_tag, created_at FROM score_reports ORDER BY id"
                ).fetchall()
            )
            audit_events = tuple(
                AuditEvent(
                    seq=r[0],
                    at=r[1],
                    actor=r[2],
                    action=r[3],
                    entity_type=r[4],
                    entity_id=r[5],
                    tenant_id=r[6],
                    payload=tuple(sorted(r[7].items())),
                    prev_digest=r[8],
                    digest=r[9],
                )
                for r in cur.execute(
                    "SELECT seq, at, actor, action, entity_type, entity_id,"
                    " tenant_id, payload, prev_digest, digest"
                    " FROM audit_events ORDER BY seq"
                ).fetchall()
            )
        return StoredState(
            proposals=proposals,
            assessments=assessments,
            submissions=submissions,
            reports=reports,
            audit_events=audit_events,
        )

    def health(self) -> dict[str, Any]:
        row = self._conn.execute(
            "SELECT count(*) FROM audit_events"
        ).fetchone()
        return {"ok": True, "audit_events": row[0] if row else 0}
