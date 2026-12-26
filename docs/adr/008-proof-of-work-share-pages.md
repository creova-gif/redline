# ADR-008: Public Proof-of-Work Pages — Share Tokens & License Gate

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
Wedge #35 is *"managers recruit in public"*: a scored candidate
submission must be publishable as a link anyone can open — no login,
no tenant dashboard. That needs three things: a credential bound to
one report (not the tenant), a redacted public view of a
`ScoreReport`, and a license gate so the surface stays a paid feature
(`Feature.PROOF_OF_WORK_PAGES`, already in `ee/license.py` at the
startup tier).

## Decision
- **`srv/share.py`** — share tokens use the same offline-verifiable
  format as license tokens: `b64url(canonical_payload).hmac_sha256`.
  Payload is `{kind: "share", report_id, issued_at}` — the `kind` tag
  separates domains so a license token can never verify as a share
  token and vice versa. Tokens are bearer-scoped to exactly one
  report; they are not revocable (pilot scope — revocation lists are
  a provisioning concern).
- **`POST /v1/reports/{id}/share`** — license-gated mint. The caller
  presents a license token (`license` field); the API verifies
  signature + expiry against the deployment secret and requires
  `Feature.PROOF_OF_WORK_PAGES` via `ee.license.require_feature`.
  `now` is caller-supplied (default: wall clock) so tests stay
  deterministic and audit honesty is preserved. Check order:
  feature-configured → report exists (404) → license valid (403) —
  a not-configured deployment rejects uniformly instead of leaking
  entity existence.
- **`GET /v1/share/{token}`** — public, unauthenticated. Verifies the
  token and returns `proof_of_work_doc`: a deliberately redacted view
  (dimension scores, rubric version, result tag, issued_at) plus an
  `attestation` anchor — the `assessment.scored` audit event's
  `seq`/`digest`. No tenant internals, no candidate identity, no
  flaw ids, no raw telemetry.
- **Single deployment secret** — `REDLINE_API_SECRET` signs both
  license and share tokens in the pilot config. Domain separation is
  the payload's `kind`/shape, not the key. Split secrets land with
  real provisioning.
- **`srv/mint_license.py`** — vendor-side CLI that mints license
  tokens via `ee.license.issue_license`; secrets from env only.
- **Web** — `/proof/[token]` is a server component fetching
  `/v1/share/{token}` directly (public endpoint, `no-store`);
  `/api/share` is a server-side proxy that injects
  `REDLINE_DEMO_LICENSE` so the license token never reaches the
  browser. The Editor surfaces the share path after scoring.

## Consequences
- The startup tier's signature artifact is now exercisable end-to-end:
  score → mint → public page with a chain-verified attestation anchor.
- Deny-by-default holds: no `REDLINE_API_SECRET` → sharing is off;
  no/invalid/expired license → 403; forged share token → 403;
  well-formed token for a missing report → 404.
- Revocation, per-tenant secrets, and expiry on share tokens are
  deliberately deferred to provisioning — documented pilot scope.
