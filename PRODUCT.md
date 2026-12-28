# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Employer / hiring team (primary):** an eng or design lead who wants a
  work-sample signal a résumé and a chat can't give. Assigns flawed
  proposals, reads rubric ScoreReports, mints proof links.
- **Candidate:** receives one `rlc_` invite link, marks up a flawed
  proposal (comments, edits, declared AI delegation), submits, keeps a
  sealed attestation — and later a portable proof page.
- **Ops / platform admin:** provisions tenant API keys via
  `srv/provision.py`; administers the shared flawed-proposal library.

## Product Purpose

Redline is an "Edit-a-Flawed-Proposal" work-sample hiring engine. Instead
of take-homes or leetcode, a candidate reviews a deliberately flawed
proposal; what they *question, fix, and delegate to AI* is what gets
scored. Every state transition is hash-chained into a tamper-evident
audit trail; AI telemetry is hashed, never stored raw.

Success: a design-partner pilot runs real assessments and a held-out
eval proves the rubric discriminates (M3 gate — the one item that is
not code).

## Positioning

Scores behavior, not output: the submission artifact (marks + declared
AI ops + a chained audit trail) is the evaluable unit — a mechanism
neighboring ATSs and work-sample tools don't copy, because they score
the deliverable, not the judgment shown in producing it.

## Operating Context

- Employer flow: provision key → `POST /v1/assessments` (or `/pipeline`
  UI) → mint `/a/rlc_…` invite → candidate marks → `ScoreReport` →
  optional `/proof/{token}` public share page → `GET /v1/audit`
  self-verification.
- Candidate flow: open invite → read redacted proposal → mark → submit
  before `due_at` (wall-clock enforced) → sealed attestation.
- Services: stdlib-Python API (`srv/`), Postgres via `srv/pgstore.py`,
  Next.js web (`web/`). Dev keys are DEV-only seeded material.

## Capabilities and Constraints

- Deterministic engine (`src/`): timestamps are caller-declared claims;
  wall-clock enforcement (deadlines) happens only at ingest.
- Auth: `rlk_` API keys (tenant/platform scopes, hash-only at rest);
  `rlc_` invite tokens pin one assessment; share tokens are HMAC
  capability URLs. License-gated features live under `ee/`.
- Redaction by construction: candidate-facing docs never carry flaws,
  ground-truth fixes, or tenant internals; score reports never reach
  the candidate path.
- Undecided/outstanding (inferred): no employer login — pipeline rides
  the deployment key; no billing/email integration; per-token use
  limits not implemented.

## Brand Commitments

"Redline" — the résumé gets struck through; the edit is the product.
Tagline system: *"says who?"* Mark vocabulary: vermilion strikes,
margin annotations (Caveat hand), seal/attestation moments. Paper kit
`01MATD4FD7S92FQ2HMCPD279TK` is the visual authority (inferred: kit
tokens summarized in DESIGN.md).

## Evidence on Hand

- Working engine + API with 152 passing tests incl. live-Postgres suite.
- Demo editor fixture (`web/public/proposal.fixture.json`).
- No real tenants, submissions, or outcome data yet — nothing
  invented anywhere.

## Product Principles

- The chain is the claim: integrity is verifiable, not asserted.
- The candidate keeps an artifact: proof travels with the person, not
  the platform.
- Redact by construction, not by filter.
- Credentials are capabilities: smallest scope that can do the job.
- Never inflate a gate: `synthetic`/`pilot`/`production` tags say what
  the data actually is.
