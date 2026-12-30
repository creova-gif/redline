"""Recruiter users — per-person dashboard identity (M3).

The dashboard passphrase gates the install; users give each recruiter a
name so the audit chain records ``apikey:{id}/recruiter:{username}``
instead of one anonymous actor. Passwords are PBKDF2-HMAC-SHA256 —
only the salted hash is persisted, same posture as api key hashes
(THREAT_MODEL). Usernames are globally unique so the open login
endpoint needs no tenant hint (single-tenant installs; the tenant is
read from the user record).

Provisioning is API-driven (``POST /v1/users``, tenant-keyed) — unlike
api keys, users are self-serve inside a tenant.
"""
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from srv.store import Store

_PBKDF2_ITERATIONS = 210_000
_PBKDF2_SALT_BYTES = 16
_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,31}$")


@dataclass(frozen=True)
class User:
    """Recruiter account. ``password_hash`` never leaves the store."""

    id: str
    tenant_id: str
    username: str
    display_name: str
    password_hash: str
    created_at: str
    disabled_at: str | None = None


def valid_username(username: str) -> bool:
    return bool(_USERNAME_RE.match(username))


def hash_password(plaintext: str) -> str:
    salt = secrets.token_bytes(_PBKDF2_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", plaintext.encode("utf-8"), salt, _PBKDF2_ITERATIONS
    )
    return f"pbkdf2${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(plaintext: str, stored: str) -> bool:
    """Constant-time check; malformed stored hashes fail closed."""
    try:
        scheme, iters, salt_hex, digest_hex = stored.split("$", 3)
        if scheme != "pbkdf2":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            plaintext.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iters),
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def mint_user(
    tenant_id: str,
    username: str,
    display_name: str,
    password: str,
    created_at: str,
) -> User:
    return User(
        id="user_" + secrets.token_urlsafe(8),
        tenant_id=tenant_id,
        username=username,
        display_name=display_name,
        password_hash=hash_password(password),
        created_at=created_at,
    )


SESSION_PREFIX = "rls_"
SESSION_BYTES = 24
SESSION_TTL = timedelta(hours=12)


@dataclass(frozen=True)
class Session:
    """Login session. ``token_hash`` — SHA-256 of the rls_ bearer —
    is the only persisted form (same posture as api_keys)."""

    id: str
    user_id: str
    token_hash: str
    created_at: str
    expires_at: str
    revoked_at: str | None = None


def hash_session(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


def mint_session(user_id: str, now: str) -> tuple[str, Session]:
    """Return ``(plaintext, Session)``; the plaintext is returned to
    the caller once and only the hash is stored."""
    plaintext = SESSION_PREFIX + secrets.token_urlsafe(SESSION_BYTES)
    created = datetime.fromisoformat(now)
    return plaintext, Session(
        id="sess_" + secrets.token_urlsafe(8),
        user_id=user_id,
        token_hash=hash_session(plaintext),
        created_at=now,
        expires_at=(created + SESSION_TTL).isoformat(),
    )


def resolve_session(
    plaintext: str, store: "Store", now: str
) -> Session | None:
    """Look up a presented rls_ bearer; revoked, expired, or unknown
    -> None."""
    if not plaintext.startswith(SESSION_PREFIX):
        return None
    session = store.resolve_session_token(hash_session(plaintext))
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        return None
    return session
