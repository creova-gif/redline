# ADR-011: Tenant API Keys & Provisioning — the Tenant Boundary Is the Credential

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
Through ADR-010 every `/v1` route trusted `tenant_id` from the request
body — the cross-tenant guard only compared two caller-supplied
strings. Any client could read, assign, submit, or record outcomes as
any tenant, and `GET /v1/assessments` plus `GET /v1/calibration`
aggregated across all tenants. The web proxy even carried a comment:
"production auth/scoping lands with the real gateway." A design-partner
pilot with real candidate data cannot ship on that.

Pilot constraints shape the answer: single-deployment secrets already
exist (`REDLINE_API_SECRET` for licenses/share tokens), provisioning
runs through ops tooling (`db/seed_demo.sql`, direct DB access), and
there is no identity provider to integrate against yet. OAuth/OIDC or
per-user sessions would be theater at this stage.

## Decision
- **`api_keys` table + `srv/auth.py`** — bearer keys `rlk_<urlsafe>`
  presented as `X-Api-Key`. Only the SHA-256 hash is persisted, same
  posture as telemetry `payload_hash` (THREAT_MODEL): a leaked
  `api_keys` table yields no usable credentials. `revoked_at` kills a
  key immediately at resolve time.
- **Two scopes.** `tenant` keys bind to one `tenant_id` and are
  required for every `/v1` route except the two designed-open
  endpoints (`GET /healthz`, `GET /v1/share/{token}` — the proof page
  is already a capability URL). `platform` keys administer the
  proposal library (`POST /v1/proposals`) and cannot read tenant data
  — least privilege both directions.
- **Tenant resolves from the credential, never the body.** Where a
  body still carries `tenant_id` it must equal the key's tenant
  (403). Reads scope to the key's tenant: list endpoints filter,
  single-entity reads return 404 (not 403 — existence isn't leaked),
  and `GET /v1/calibration` filters reports + outcomes to the key's
  tenant. `Store.list_outcomes(tenant_id)` gains the parameter.
- **Audit actor derives from the credential** — `apikey:{id}` with
  `X-Actor` demoted to self-asserted context (`apikey:{id}/x-actor`).
  Identity can no longer be spoofed by a header.
- **No key-minting endpoint.** Provisioning is an ops action:
  `python -m srv.provision --dsn … --tenant <id>` (and `--revoke`,
  `--scope platform`) writes through the store and prints the
  plaintext once. Memory-store dev servers seed via
  `python -m srv.api --bootstrap tenant:<id>|platform` or
  `bootstrap_key()` in tests. `db/seed_demo.sql` carries two
  documented DEV-only keys (`rlk_demo_*_dev_only`) so the local pilot
  flow keeps working; the compose header already marks the file
  local-dev-only.
- **Web proxies inject `REDLINE_API_KEY` server-side.** The candidate
  browser never sees a credential; each web deployment is bound to one
  tenant key, and the engine rejects any body `tenant_id` that
  disagrees with it.

## Consequences
- Candidate submissions ride the *tenant's* key held by the web
  deployment — a candidate can still submit to any assessment_id they
  know inside that tenant. Acceptable for the pilot (ids are
  unguessable; the threat model treats candidate links as
  capabilities); per-assessment tokens are the follow-up if a partner
  needs them.
- Platform scope is intentionally narrow (proposal CRUD) — no
  cross-tenant read exists at all. Support/debug access to tenant data
  must mint a tenant key per tenant, which is itself audit-visible.
- `X-Actor` alone is gone as identity: tests that asserted
  caller-controlled actors now assert `apikey:`-prefixed actors.
- Alternatives rejected: caller-supplied `tenant_id` + shared secret
  (spoofable, status quo); JWT/OIDC (no IdP in the pilot, premature);
  mTLS (real later for partner ATS integrations, heavy for now).
