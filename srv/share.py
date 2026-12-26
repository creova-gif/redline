"""Share tokens for public proof-of-work pages (M2->M3, wedge #35).

Same offline-verifiable format as ``ee/license`` tokens:
``b64url(canonical_payload).hmac_sha256(payload, secret)``. A share
token binds exactly one ``report_id`` — it is not a bearer credential
for anything else. The verification secret lives in deployment config.
"""
import base64
import hashlib
import hmac
import json

from src.schemas import ScoreReport


class ShareError(Exception):
    """Raised when a share token is malformed or fails verification."""


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64d(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _canonical(payload: dict) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _sign(payload_b64: str, secret: str) -> str:
    return hmac.new(
        secret.encode(), payload_b64.encode(), hashlib.sha256
    ).hexdigest()


def mint_share_token(*, report_id: str, issued_at: str, secret: str) -> str:
    """Mint a share token bound to one report. Deterministic."""
    if not secret:
        raise ShareError("no share secret configured")
    payload = {
        "kind": "share",
        "report_id": report_id,
        "issued_at": issued_at,
    }
    payload_b64 = _b64e(_canonical(payload))
    return f"{payload_b64}.{_sign(payload_b64, secret)}"


def verify_share_token(token: str, secret: str) -> str:
    """Verify a share token; returns the bound report_id."""
    if not secret:
        raise ShareError("no share secret configured")
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError:
        raise ShareError("malformed share token") from None
    if not hmac.compare_digest(signature, _sign(payload_b64, secret)):
        raise ShareError("share signature mismatch")
    try:
        payload = json.loads(_b64d(payload_b64))
        if payload.get("kind") != "share":
            raise ShareError("not a share token")
        report_id = str(payload["report_id"])
    except (ValueError, KeyError, TypeError) as e:
        raise ShareError(f"invalid share payload: {e}") from e
    return report_id


def proof_of_work_doc(
    report: ScoreReport,
    *,
    attestation: dict | None,
) -> dict:
    """The redacted public view of a ScoreReport.

    Deliberately excludes tenant internals, candidate identity, planted-
    flaw ids and raw telemetry — the public page shows what the work
    scored, plus a chain attestation anchor for tamper-evidence.
    """
    return {
        "type": "ProofOfWork",
        "report_id": report.id,
        "rubric_version": report.rubric_version,
        "result_tag": report.result_tag.value,
        "issued_at": report.created_at,
        "scores": [
            {"dimension": s.dimension.value, "score": s.score}
            for s in report.scores
        ],
        "attestation": attestation,
    }
