"""Candidate invite tokens (M2->M3, ADR-012).

An invite binds one ``rlc_`` bearer token to one assessment. The
candidate flow — open link → fetch the flawed doc → submit marks —
never touches a tenant API key: the token *is* the capability, scoped
to a single assessment. Only the SHA-256 hash is persisted (same
posture as ``api_keys`` and telemetry payloads).

Two properties the tenant key could not give candidates:

- **pinning** — a token submits to exactly one assessment_id, never
  "any assessment in the tenant";
- **revocation** — an employer can kill a link without rotating a
  deployment-wide secret.

The invite doc is deliberately redacted: the proposal's planted
``flaws`` (incl. ground-truth fixes) never leave the server — the
candidate sees title, domain, and body only.
"""
import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from src.schemas import Assessment, FlawedProposal
from srv.auth import hash_api_key  # same sha256 discipline

if TYPE_CHECKING:
    from srv.store import Store

TOKEN_PREFIX = "rlc_"
TOKEN_BYTES = 24


@dataclass(frozen=True)
class CandidateToken:
    """Provisioned invite credential for one assessment."""

    id: str
    assessment_id: str
    token_hash: str
    label: str
    created_at: str
    revoked_at: str | None = None


def mint_candidate_token(
    assessment_id: str, label: str, created_at: str
) -> tuple[str, CandidateToken]:
    """Return ``(plaintext, CandidateToken)`` — plaintext shown once."""
    plaintext = TOKEN_PREFIX + secrets.token_urlsafe(TOKEN_BYTES)
    tok = CandidateToken(
        id="ctok_" + secrets.token_urlsafe(8),
        assessment_id=assessment_id,
        token_hash=hash_api_key(plaintext),
        label=label,
        created_at=created_at,
    )
    return plaintext, tok


def resolve_candidate_token(
    plaintext: str, store: "Store"
) -> CandidateToken | None:
    """Look up a presented invite; revoked or unknown -> None."""
    if not plaintext.startswith(TOKEN_PREFIX):
        return None
    tok = store.resolve_candidate_token(hash_api_key(plaintext))
    if tok is None or tok.revoked_at is not None:
        return None
    return tok


def invite_doc(
    assessment: Assessment, proposal: FlawedProposal
) -> dict[str, Any]:
    """The candidate-facing assessment doc — no tenant internals, no
    flaw anchors, no ground-truth fixes."""
    return {
        "type": "CandidateInvite",
        "assessment_id": assessment.id,
        "status": assessment.status.value,
        "assigned_at": assessment.assigned_at,
        "due_at": assessment.due_at,
        "proposal": {
            "id": proposal.id,
            "title": proposal.title,
            "domain": proposal.domain.value,
            "version": proposal.version,
            "body": proposal.body,
        },
    }
