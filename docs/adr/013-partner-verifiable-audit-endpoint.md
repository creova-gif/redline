# ADR-013: Partner-Verifiable Audit Endpoint

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The audit chain is the product's core integrity claim — every
assign/submit/score/invite transition is hash-chained and
tamper-evident. But until now only *we* could check it: tenants had
to trust that the chain behind the API was intact. A trust product
that asks for trust without exposing verification is a slogan, not a
mechanism. For a design partner's security review, "re-walk it
yourself" has to be an API call, not a promise.

The hard constraint is multi-tenancy: the chain is *shared* across
tenants (one sequence, one head), so returning the raw log would
leak other tenants' activity — entity ids, actions, timestamps.

## Decision
- **`GET /v1/audit`** (tenant key only) returns an `AuditVerify` doc:
  - `events` — the caller-tenant's own events, verbatim: every field
    the digest commits to (`seq`, `at`, `actor`, `action`,
    `entity_type`, `entity_id`, `tenant_id`, `payload`,
    `prev_digest`) plus `digest`. A partner recomputes
    `sha256(canonical(body))` per event and proves their slice was
    not altered — no trust in our verifier required.
  - `head` — the global chain tail (`seq`/`at`/`digest`); pinning it
    externally (timestamping, publishing) binds the *shared* chain,
    since any later rewrite of any tenant's history changes it.
  - `verified` — the server re-walked the whole chain successfully;
    and `genesis`/`chain_length` for orientation.
- **Scope:** tenant keys only — platform keys administer the proposal
  library and hold no tenant data, so the route 403s them.
- **Visibility:** events are filtered to `event.tenant_id == key`'s.
  Seq gaps in a tenant's slice are expected — other tenants' writes
  occupy them — and carry no cross-tenant detail.

## Consequences
- A partner can verify event-level integrity client-side today
  (digests recompute from returned bodies; the test suite does it).
- What a tenant *cannot* verify alone is absence of their own
  deleted events — only an externally notarized head gives that;
  the endpoint exposes the head so that pattern is possible.
- O(chain) re-verification per call is fine at pilot scale; if a
  partner hammers it we can cache the last verified head.
- Cross-tenant meta-leak is limited to `chain_length` (the shared
  chain's size) — acceptable; no entity data crosses.
