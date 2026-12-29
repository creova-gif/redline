# API Reference — `redline` engine

Base: `REDLINE_API_URL` (dev default `http://localhost:8321`).
All bodies are JSON. Errors: `{ "error": "…" }` with a matching HTTP
status (`400` bad input · `401` missing/invalid credential · `403`
wrong scope or license · `404` unknown · `409` past due).

## Credentials

| Header | Carries |
|---|---|
| `X-Api-Key` | `rlk_…` tenant or platform key (tenant routes) |
| `X-License` | license token for gated features (share, outcomes, calibration) |
| `X-Actor` | self-asserted context appended to the audit actor (never identity) |

Scope rules: `rlk_` **tenant** keys see only their tenant; **platform**
keys administer shared resources but cannot read tenant data. Invite
(`rlc_`) and share tokens are in-path capabilities — no key needed.

## Open routes (no `X-Api-Key`)

| Method & path | Returns | Notes |
|---|---|---|
| `GET /healthz` | `200 {status:"ok"}` | liveness |
| `GET /v1/share/{token}` | `200` proof-of-work doc | public, redacted |
| `GET /v1/invite/{token}` | `200 CandidateInvite` | redacted doc — no flaws, no tenant |
| `POST /v1/invite/{token}/submit` | `201 SubmissionAccepted` | seals + attestation digest; `409 invite past due` after `due_at` |
| `POST /v1/feedback` | `201 Feedback` | open intake; a valid key binds `tenant_id`, anonymous stays `""`; body ≤4000 chars |

## Tenant routes (`X-Api-Key` required)

| Method & path | Returns | Notes |
|---|---|---|
| `POST /v1/roles` | `201 Role` | create a hiring role (`title`, `domain`, optional `public_slug`); id minted server-side |
| `GET /v1/roles` | `200 {roles[]}` | tenant-scoped list |
| `POST /v1/candidates` | `201 Candidate` | register a candidate (`display_name`, `external_ref`); id minted server-side |
| `GET /v1/candidates` | `200 {candidates[]}` | tenant-scoped list |
| `POST /v1/assessments` | `201 Assessment` | assign proposal→candidate; `tenant_id` injected from key if omitted |
| `GET /v1/assessments` | `200 {assessments[]}` | tenant-scoped list |
| `GET /v1/assessments/{id}` | `200 Assessment` | 404 if not yours |
| `POST /v1/assessments/{id}/invite` | `201 {token, invite_url}` | plaintext `rlc_` shown once |
| `DELETE /v1/assessments/{aid}/invite/{tid}` | `200 {revoked:true}` | revoke a minted invite |
| `POST /v1/submissions` | `201 SubmissionAccepted` | tenant-side submit+score (no `due_at` enforcement — employer discretion) |
| `GET /v1/reports` | `200 {reports[]}` | tenant-scoped |
| `GET /v1/reports/{id}` | `200 ScoreReport` | rubric breakdown + pilot flag |
| `POST /v1/reports/{id}/share` | `201 {token, url}` | **license-gated** `PROOF_OF_WORK_PAGES` |
| `POST /v1/outcomes` | `201 Outcome` | **license-gated** `ATS_CALIBRATION`; hire/no-hire record |
| `GET /v1/outcomes` | `200 {outcomes[]}` | tenant-scoped |
| `GET /v1/calibration` | `200 CalibrationReport` | **license-gated**; score↔outcome alignment |
| `GET /v1/audit` | `200 AuditVerify` | your events + `head` + `verified` + `chain_length` — re-walkable |
| `GET /v1/feedback` | `200 {feedback[]}` | tenant sees own; platform sees all |

## Shared library (any valid scope)

| Method & path | Returns | Notes |
|---|---|---|
| `GET /v1/proposals` | `200 {proposals[]}` | flawed-proposal library, flaws included (employers are the audience) |
| `GET /v1/proposals/{id}` | `200 FlawedProposal` | 404 unknown |
| `POST /v1/proposals` | `201 FlawedProposal` | publish a proposal + planted flaws |

## Key/ops endpoints used by web proxies

The `web/app/api/*` proxies inject `X-Api-Key` server-side so the
browser holds no credential. Dashboard-gated proxies
(`REDLINE_DASHBOARD_TOKEN` cookie): `/api/assessments`,
`/api/reports`, `/api/proposals`, `/api/share`, `/api/outcomes`,
`/api/roles`, `/api/candidates`.
Open proxies: `/api/invite/*`, `/api/submissions`, `/api/feedback`,
`/api/auth`.

## Behavioral notes

- **Idempotency:** `POST /v1/invite/{token}/submit` on an
  already-submitted invite returns the closed state (`200` on the doc,
  `status != assigned`), not a duplicate write.
- **Pagination:** none at pilot scale — lists return full tenant
  slices. Documented in `docs/SYSTEM_DESIGN.md`.
- **Rate limiting:** none at the engine; the web tier is the
  boundary for pilot traffic. A gateway limit is recommended before
  public deployment (`docs/OPERATIONS.md`).
