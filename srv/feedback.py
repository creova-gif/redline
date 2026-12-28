"""Feedback records (M2→M3) — pilot feedback collection.

A Feedback is deliberately minimal: who-ish said it (source), what
they said (body), when the server heard it (at). ``tenant_id`` is ""
for anonymous writes; a tenant key on the request binds it.

The POST route is open — candidates and visitors hold no credential.
Writes are chain-attested like everything else so the record of *that*
feedback arrived is tamper-evident even if the body is later deleted.
"""
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Feedback:
    id: str
    tenant_id: str  # "" = anonymous
    source: str
    body: str
    at: str


def new_feedback(
    *, source: str, body: str, at: str, tenant_id: str = ""
) -> Feedback:
    fid = "fb_" + hashlib.sha256(
        f"{tenant_id}|{source}|{body}|{at}".encode()
    ).hexdigest()[:16]
    return Feedback(
        id=fid, tenant_id=tenant_id, source=source, body=body, at=at
    )
