# ADR-012: Candidate Invite Tokens — One Credential Per Assessment

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
ADR-011 gave tenants API keys, but left the candidate flow riding the
*tenant's* key held by the web deployment — any candidate could submit
to any `assessment_id` inside that tenant (noted as accepted-for-now
in the ADR). The candidate surface also had no way to fetch the flawed
document: the editor ran on a fixture. For a design partner to send a
real link — open → read the proposal → mark it up → submit — the
invite itself must be the credential.

## Decision
- **`candidate_tokens` table + `srv/candidate.py`** — `rlc_<urlsafe>`
  bearers, SHA-256 hash only at rest, `revoked_at` for per-invite
  kill, `assessment_id` FK. Same discipline as `api_keys`.
- **`POST /v1/assessments/{id}/invite`** (tenant key, owned
  assessment) — mints a token, chains `invite.minted` audit-first
  (ADR-007), returns `{token, path: "/a/{token}", token_id}`.
  Plaintext shown once.
- **`DELETE /v1/assessments/{id}/invite/{token_id}`** — revokes,
  scoped to the parent assessment (a token id can't be revoked under
  a different assessment), chains `invite.revoked`.
- **`GET /v1/invite/{token}`** — open route (the token is the
  credential). Returns a *redacted* `CandidateInvite` doc: status,
  due_at, and the proposal's title/domain/body — **never** `flaws`,
  `ground_truth_fix`, tenant, or candidate ids. The scored surface
  stays server-side.
- **`POST /v1/invite/{token}/submit`** — open route. The Submission
  doc's `assessment_id` must equal the token's binding and its
  `tenant_id` the assessment's tenant (403 otherwise). Runs the same
  submit+score path but returns `SubmissionAccepted` with a chain
  attestation (`action`/`seq`/`digest` of the scoring event) — **not**
  the ScoreReport. The score is the employer's artifact; the candidate
  gets proof their marks were recorded and sealed.
- **Audit actors**: candidate writes attribute to
  `candidate:{token_id}` — distinguishable from `apikey:` actors at a
  glance.
- **Web proxies** `/api/invite/[token]` (GET) and
  `/api/invite/[token]/submit` (POST) hold **no credential at all** —
  the invite path needs zero secrets on the web tier.

## Consequences
- The candidate no longer rides a tenant key: pinning is the
  security property, revocation the operational one.
- Multiple live tokens per assessment are allowed (e.g. re-sent
  links); each is independently revocable.
- `POST …/submit` enforces `due_at` on **server wall-clock** at
  ingest → 409 `invite past due` (revised from the initial "clock
  semantics are the employer's lever" stance: a deadline the
  candidate can bypass by writing an earlier `submitted_at` is not a
  deadline). Ingest-time checks don't touch engine determinism —
  replayed state never re-runs enforcement. The tenant-keyed submit
  path stays unenforced by design: accepting a late candidate is
  employer discretion, and the chain records the declared
  `submitted_at` honestly either way.
- `report_id` in the acceptance lets the employer's side correlate
  (the report itself remains tenant-key-only to read).
- Follow-up if partners ask: per-token use limits, invite expiry
  timestamps, and the candidate-facing `/a/[token]` editor page
  consuming `GET /api/invite/{token}`.
