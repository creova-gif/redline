# Security — `redline`

The threat model lives in `docs/THREAT_MODEL.md` (with executable
coverage in `tests/test_threat_model.py`); reporting policy is root
`SECURITY.md`. This file is the operational security reference.

## Trust boundaries

| Boundary | Control |
|---|---|
| Browser → web proxies | proxies inject `X-Api-Key` server-side; browser never holds a credential |
| Public → employer surface | `web/middleware.ts`: dashboard passphrase → expiring HttpOnly cookie (`rl_dash`), deny-by-default in production |
| Candidate → invite routes | `rlc_` token *is* the credential — one assessment, no account, revocable, `due_at` enforced on server wall-clock |
| Client → engine | `rlk_` key scope: tenant keys see own tenant only; platform keys can't read tenant data |
| Feature → license | `X-License` gates `PROOF_OF_WORK_PAGES` + `ATS_CALIBRATION` |
| Doc → candidate | redaction by construction — the invite doc type has no flaw/tenant fields |

## Secrets

- **At rest:** API keys, invite tokens, share tokens are SHA-256
  digests only. Plaintext is returned once at mint and never logged.
- **In env:** `REDLINE_API_SECRET` (signing), `REDLINE_DASHBOARD_TOKEN`
  (web gate), `REDLINE_API_KEY` (proxy identity), `REDLINE_DSN`,
  `REDLINE_DEMO_LICENSE`. See `.env.example`. None may be committed;
  `git status`/`git diff` review before commits is the standing rule.
- **Rotation:** single deployment secret signs both license and share
  tokens — rotate together; flagged for separation if the EE surface
  grows (ADR-005).

## Audit & integrity

- Every mutation is an `audit_events` row: `seq`, `prev_digest`,
  `digest = sha256(canonical(body))`. Tamper → `verified:false` on
  `GET /v1/audit`, and partners can re-walk the digests themselves.
- Actors are derived (`apikey:{id}`, `api:anonymous`); `X-Actor` is
  recorded as self-asserted context, never trusted as identity.
- Known limit (ADR-013): a tenant can prove returned events are
  untampered; proving *absence* of a deleted event requires
  external notarization of `head` — which is what `head` enables.

## Injection / input hygiene

- All SQL goes through `pgstore.py` parameterized queries — no string
  interpolation of request data.
- Request bodies are size/field-checked at the route layer
  (e.g., feedback `body` capped at 4000 chars, required-field 400s).
- JSON in, JSON out — no server-side HTML rendering of user content;
  the web tier escapes via React.

## Deny-by-default posture

- Unset `REDLINE_DASHBOARD_TOKEN` → employer surfaces open in dev,
  **deny in production** (never silently open).
- Missing license → gated features 403 with a clear error, not a
  degraded path.
- Revoked/expired invite → friendly closed state, not an error page.

## Known pilot-grade limits (honest, documented)

- Recruiter IAM exists (`users` + `user_sessions`, PBKDF2-HMAC-SHA256
  hash-only passwords, `rls_` session bearers hash-only + 12h TTL +
  revocable) — but the **shared passphrase remains as an ops fallback**
  and there is no MFA, no password reset flow, and no login rate
  limiting at the engine (edge/gateway recommended). SSO/RBAC are
  still out of scope for pilot.
- No rate limiting at the engine — recommended at the deployment's
  edge/gateway before public exposure.
- Single-process engine: the audit lock serializes writes; a crash
  mid-write is atomic at the PG layer (each event is one insert).
- `submitted_at` and friends are caller-declared claims — the chain
  attests them, policy enforcement is ingest-time wall-clock only.
