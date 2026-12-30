"""Persistence port for the redline service layer (M2->M3).

The engine is deliberately in-memory and pure (ADR-003); this module
defines the write-through boundary that a service wraps around it. Two
implementations exist:

- ``MemoryStore`` — stdlib-only, used by the dev API and tests.
- ``srv.pgstore.PostgresStore`` — psycopg-backed, mirrors
  ``db/schema.sql`` (optional ``psycopg`` dependency).

Org scaffolding rows (tenants/roles/candidates) are intentionally not
part of this surface: the engine never sees them, and in Postgres they
are seeded provisioning data (``db/seed_demo.sql``) — FK enforcement is
the database's job, not the store's.
"""
from dataclasses import replace
from typing import NamedTuple, Protocol

from ee.calibration import Outcome
from src.audit import AuditEvent
from src.schemas import (
    Assessment,
    Candidate,
    FlawedProposal,
    Role,
    ScoreReport,
    Submission,
    Tenant,
)
from srv.auth import ApiKey
from srv.candidate import CandidateToken
from srv.feedback import Feedback
from srv.users import Session, User


class StoredState(NamedTuple):
    """Everything the engine needs to come back after a restart."""

    proposals: tuple[FlawedProposal, ...]
    assessments: tuple[Assessment, ...]
    submissions: tuple[Submission, ...]
    reports: tuple[ScoreReport, ...]
    audit_events: tuple[AuditEvent, ...]


class Store(Protocol):
    """Write-through persistence for engine transitions."""

    def put_proposal(self, proposal: FlawedProposal) -> None: ...

    def put_assessment(self, assessment: Assessment) -> None: ...

    def put_submission(self, submission: Submission) -> None: ...

    def put_report(self, report: ScoreReport) -> None: ...

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None: ...

    def put_outcome(self, outcome: Outcome, tenant_id: str) -> None: ...

    def list_outcomes(self, tenant_id: str) -> tuple[Outcome, ...]: ...

    def put_api_key(self, key: ApiKey) -> None: ...

    def resolve_api_key(self, key_hash: str) -> ApiKey | None:
        """Look up a provisioned key by its hash; unknown -> None."""
        ...

    def revoke_api_key(self, key_id: str, at: str) -> bool:
        """Mark a key revoked. Returns False if no active key matched."""
        ...

    def put_candidate_token(self, token: CandidateToken) -> None: ...

    def resolve_candidate_token(
        self, token_hash: str
    ) -> CandidateToken | None:
        """Look up an invite by its hash; unknown -> None."""
        ...

    def revoke_candidate_token(
        self, token_id: str, assessment_id: str, at: str
    ) -> bool:
        """Mark an invite revoked — scoped to its assessment so a
        token id can't be revoked under a different parent. Returns
        False if no active token matched."""
        ...

    def put_tenant(self, tenant: Tenant) -> None: ...

    def put_role(self, role: Role) -> None: ...

    def list_roles(self, tenant_id: str) -> tuple[Role, ...]: ...

    def put_candidate(self, candidate: Candidate) -> None: ...

    def list_candidates(
        self, tenant_id: str
    ) -> tuple[Candidate, ...]: ...

    def put_feedback(self, feedback: Feedback) -> None: ...

    def list_feedback(
        self, tenant_id: str | None = None
    ) -> tuple[Feedback, ...]:
        """tenant_id=None -> all rows (platform ops view)."""
        ...

    def put_user(self, user: User) -> None: ...

    def get_user(self, username: str) -> User | None:
        """By globally-unique username — open login has no tenant hint."""
        ...

    def get_user_by_id(self, user_id: str) -> User | None:
        """Session rows FK to user_id; login resolution goes through
        username, session resolution through id."""
        ...

    def list_users(self, tenant_id: str) -> tuple[User, ...]: ...

    def disable_user(self, username: str, at: str) -> bool: ...

    def put_session(self, session: Session) -> None: ...

    def resolve_session_token(self, token_hash: str) -> Session | None: ...

    def revoke_session(self, session_id: str, at: str) -> bool: ...

    def load_state(self) -> StoredState:
        """Full read for engine rehydration on boot."""
        ...


class MemoryStore:
    """In-process store — dev server + test double."""

    def __init__(self) -> None:
        self.proposals: dict[str, FlawedProposal] = {}
        self.assessments: dict[str, Assessment] = {}
        self.submissions: dict[str, Submission] = {}
        self.reports: dict[str, ScoreReport] = {}
        self.audit_events: list[AuditEvent] = []
        # keyed by assessment_id — latest decision wins; the tenant
        # travels with the row so calibration stays tenant-scoped
        self.outcomes: dict[str, tuple[Outcome, str]] = {}
        # keyed by key_hash — plaintext is never held
        self.api_keys: dict[str, ApiKey] = {}
        # keyed by token_hash — candidate invite credentials
        self.candidate_tokens: dict[str, CandidateToken] = {}
        # ordered append — feedback rows are read in receipt order
        self.feedback: list[Feedback] = []
        # org provisioning data — no FK enforcement in memory, but the
        # same write/read surface so dev mode mirrors the PG path
        self.tenants: dict[str, Tenant] = {}
        self.roles: dict[str, Role] = {}
        self.candidates: dict[str, Candidate] = {}
        # keyed by username — recruiter dashboard identity
        self.users: dict[str, User] = {}
        # keyed by token_hash — session bearers, hash only
        self.sessions: dict[str, Session] = {}

    def put_proposal(self, proposal: FlawedProposal) -> None:
        self.proposals[proposal.id] = proposal

    def put_assessment(self, assessment: Assessment) -> None:
        self.assessments[assessment.id] = assessment

    def put_submission(self, submission: Submission) -> None:
        self.submissions[submission.id] = submission

    def put_report(self, report: ScoreReport) -> None:
        self.reports[report.id] = report

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None:
        self.audit_events.extend(events)

    def put_outcome(self, outcome: Outcome, tenant_id: str) -> None:
        self.outcomes[outcome.assessment_id] = (outcome, tenant_id)

    def list_outcomes(self, tenant_id: str) -> tuple[Outcome, ...]:
        return tuple(
            o for o, t in self.outcomes.values() if t == tenant_id
        )

    def put_api_key(self, key: ApiKey) -> None:
        self.api_keys[key.key_hash] = key

    def resolve_api_key(self, key_hash: str) -> ApiKey | None:
        return self.api_keys.get(key_hash)

    def revoke_api_key(self, key_id: str, at: str) -> bool:
        for h, k in self.api_keys.items():
            if k.id == key_id and k.revoked_at is None:
                self.api_keys[h] = replace(k, revoked_at=at)
                return True
        return False

    def put_candidate_token(self, token: CandidateToken) -> None:
        self.candidate_tokens[token.token_hash] = token

    def resolve_candidate_token(
        self, token_hash: str
    ) -> CandidateToken | None:
        return self.candidate_tokens.get(token_hash)

    def revoke_candidate_token(
        self, token_id: str, assessment_id: str, at: str
    ) -> bool:
        for h, t in self.candidate_tokens.items():
            if (
                t.id == token_id
                and t.assessment_id == assessment_id
                and t.revoked_at is None
            ):
                self.candidate_tokens[h] = replace(t, revoked_at=at)
                return True
        return False

    def put_tenant(self, tenant: Tenant) -> None:
        self.tenants[tenant.id] = tenant

    def put_role(self, role: Role) -> None:
        self.roles[role.id] = role

    def list_roles(self, tenant_id: str) -> tuple[Role, ...]:
        return tuple(
            r for r in self.roles.values() if r.tenant_id == tenant_id
        )

    def put_candidate(self, candidate: Candidate) -> None:
        self.candidates[candidate.id] = candidate

    def list_candidates(
        self, tenant_id: str
    ) -> tuple[Candidate, ...]:
        return tuple(
            c for c in self.candidates.values() if c.tenant_id == tenant_id
        )

    def put_feedback(self, feedback: Feedback) -> None:
        self.feedback.append(feedback)

    def list_feedback(
        self, tenant_id: str | None = None
    ) -> tuple[Feedback, ...]:
        return tuple(
            f for f in self.feedback
            if tenant_id is None or f.tenant_id == tenant_id
        )

    def put_user(self, user: User) -> None:
        self.users[user.username] = user

    def get_user(self, username: str) -> User | None:
        return self.users.get(username)

    def get_user_by_id(self, user_id: str) -> User | None:
        return next(
            (u for u in self.users.values() if u.id == user_id), None
        )

    def list_users(self, tenant_id: str) -> tuple[User, ...]:
        return tuple(
            u for u in self.users.values() if u.tenant_id == tenant_id
        )

    def disable_user(self, username: str, at: str) -> bool:
        u = self.users.get(username)
        if u is None or u.disabled_at is not None:
            return False
        self.users[username] = replace(u, disabled_at=at)
        return True

    def put_session(self, session: Session) -> None:
        self.sessions[session.token_hash] = session

    def resolve_session_token(self, token_hash: str) -> Session | None:
        return self.sessions.get(token_hash)

    def revoke_session(self, session_id: str, at: str) -> bool:
        for h, s in self.sessions.items():
            if s.id == session_id and s.revoked_at is None:
                self.sessions[h] = replace(s, revoked_at=at)
                return True
        return False

    def load_state(self) -> StoredState:
        return StoredState(
            proposals=tuple(self.proposals.values()),
            assessments=tuple(self.assessments.values()),
            submissions=tuple(self.submissions.values()),
            reports=tuple(self.reports.values()),
            audit_events=tuple(self.audit_events),
        )
