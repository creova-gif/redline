# TASKS.md — Redline — 'Edit-a-Flawed-Proposal' Work-Sample Hiring Engine

- [x] Scaffold full governance, moat pack, labs, `src/`, `tests/`, and `.docx` spec
- [x] Day 1: Core schemas, portable exports, and baseline tests
- [x] Day 2: Primary engine & audit trail
- [x] Day 3: Frontier core & reproducible `benchmarks/` + `evals/`
- [x] Day 4: Commercial `/ee` boundary & `docs/THREAT_MODEL.md` controls
- [x] Day 5: End-to-end verification & promote moat register `M1 -> M2`
- [ ] M2 -> M3 pilot-readiness track:
  - [x] `db/schema.sql` PostgreSQL 16 DDL + dataclass↔DDL parity tests
  - [x] `web/` Next.js candidate editor MVP + TS↔Python wire contract tests
  - [x] Wire editor submissions into engine ingestion (API + Postgres persistence) — `srv/` stdlib API + `Store` port, `pgstore` psycopg path, Next proxy routes, live ScoreReport round-trip
  - [x] Live-Postgres integration test (`compose.yaml` + `REDLINE_TEST_DSN` gate, CI postgres:16 service) — caught cursor-API, timestamp-round-trip, and audit-gap issues
  - [x] Public proof-of-work pages (wedge #35): `srv/share.py` HMAC share tokens, `POST /v1/reports/{id}/share` license-gated mint + `GET /v1/share/{token}` public redacted doc w/ audit attestation, `srv/mint_license.py`, `/proof/[token]` page + `/api/share` proxy
  - [x] Restart durability: `Store.load_state` read path + `Engine.hydrate` (integrity + chain verification on boot), `ordinal` on `planted_flaws`/`rubric_scores`, live-PG restart test proves lifecycle continues post-restart
  - [x] Outcome-calibration pipeline (moat #2): `outcomes` table + `POST /v1/outcomes` (license-gated, chain-attested, latest-wins upsert) + `GET /v1/calibration?tag=` (enterprise `Feature.ATS_CALIBRATION`, required result_tag) — `ee/calibration.py` now reachable end-to-end
  - [x] Tenant API keys & provisioning: `api_keys` (hash-only) + tenant/platform scopes enforced on all `/v1` routes, `srv/provision.py` mint/revoke CLI, `--bootstrap` dev seeding, web proxies inject `REDLINE_API_KEY` — caller-supplied `tenant_id` no longer trusted
  - [x] Candidate invite tokens: `candidate_tokens` + `POST /v1/assessments/{id}/invite` mint + scoped revoke, open `GET /v1/invite/{token}` redacted doc + `POST /v1/invite/{token}/submit` token-pinned scoring — candidates no longer ride the tenant key
  - [x] Candidate invite page: `/a/[token]` — server-fetched redacted doc, lean `InviteEditor` (comment/replace/delete + hashed AI telemetry via shared `OpsAccumulator`), submit through the token (server injects redacted `tenant_id`), sealed confirmation with chain attestation
  - [ ] Design-partner pilot & held-out real eval (gate for M3 promotion)
