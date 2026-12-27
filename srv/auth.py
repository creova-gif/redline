"""Tenant API keys for the service layer (M2->M3 pilot auth).

Keys are bearer credentials presented as ``X-Api-Key``. Only the
SHA-256 hash is persisted — a leaked ``api_keys`` table yields no
usable credentials (THREAT_MODEL, same posture as telemetry
payload_hash). Two scopes:

- ``tenant``   — bound to one tenant; required for all ``/v1/*``
  resource routes. The tenant is resolved from the key, never
  trusted from the request body.
- ``platform`` — proposal-library administration only
  (``POST /v1/proposals``). Platform keys cannot read tenant data.

Provisioning happens out-of-band (``python -m srv.provision`` or a
direct ``Store.put_api_key``); the API never mints keys over HTTP.
"""
import hashlib
import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # srv.store imports ApiKey from this module — type-only to
    # keep the dependency one direction at runtime
    from srv.store import Store

KEY_PREFIX = "rlk_"
KEY_BYTES = 24
PLATFORM_SCOPE = "platform"
TENANT_SCOPE = "tenant"


@dataclass(frozen=True)
class ApiKey:
    """Provisioned API credential. ``tenant_id`` is "" for platform keys."""

    id: str
    tenant_id: str
    scope: str
    key_hash: str
    label: str
    created_at: str
    revoked_at: str | None = None


def hash_api_key(plaintext: str) -> str:
    """SHA-256 of the bearer string — the only form that is stored."""
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


def mint_api_key(
    tenant_id: str, label: str, created_at: str, scope: str = TENANT_SCOPE
) -> tuple[str, ApiKey]:
    """Return ``(plaintext, ApiKey)``. The plaintext is shown once at
    provision time; only the hash is stored."""
    plaintext = KEY_PREFIX + secrets.token_urlsafe(KEY_BYTES)
    key = ApiKey(
        id="key_" + secrets.token_urlsafe(8),
        tenant_id=tenant_id if scope == TENANT_SCOPE else "",
        scope=scope,
        key_hash=hash_api_key(plaintext),
        label=label,
        created_at=created_at,
    )
    return plaintext, key


def resolve_plaintext(plaintext: str, store: "Store") -> ApiKey | None:
    """Look up a presented bearer key; revoked or unknown -> None."""
    if not plaintext.startswith(KEY_PREFIX):
        return None
    key = store.resolve_api_key(hash_api_key(plaintext))
    if key is None or key.revoked_at is not None:
        return None
    return key
