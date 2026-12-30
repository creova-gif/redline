# Deployment runbook — redline

For a self-hosted install on a single host, `install.sh` (see
`docs/INSTALL.md`) automates everything below: compose stack, secrets,
provisioning, license, library seed. This runbook is the manual path —
staging/prod hosts, existing Postgres, custom orchestration.

## Live deployment (Render + Neon)

- **API** — Render web service `redline-api` (docker runtime, free plan,
  oregon), health-check `/healthz`, env: `REDLINE_DSN`, `REDLINE_API_SECRET`.
- **Web** — Render web service `redline-web` (node runtime, `rootDir: web`,
  free plan), health-check `/login`.
- **DB** — Neon project `redline` (us-east-2, pg16, free tier; autosuspend
  — `srv/pgstore` reconnects lazily with keepalives).
- Blueprint: `render.yaml` (env secrets are `sync:false` — set in the
  Render dashboard or via the API; never committed).
- Post-deploy smoke: `API=<api> WEB=<web> REDLINE_API_KEY=rlk_…
  ./scripts/prod_smoke.sh` — exercises healthz → role → candidate →
  assign → invite → invite resolve → web candidate page; exits non-zero
  on failure. A `.github/workflows/keepalive.yml` cron pings both
  endpoints to limit free-tier spin-down.

Two processes: the **API** (`srv`, Python stdlib + optional psycopg)
and the **web** tier (Next.js — marketing site, candidate invite page,
pipeline, proof pages, server-side proxies).

## Environment variables

| Var | Tier | Required | Purpose |
| --- | --- | --- | --- |
| `REDLINE_DSN` | api | yes (PG) | Postgres DSN; `--dsn` flag overrides |
| `REDLINE_API_SECRET` | api | for share/license | HMAC secret: share tokens + license verify. Deny-by-default when unset (share minting 403s) |
| `REDLINE_API_URL` | web | yes in prod | API base URL the proxies call (default `http://localhost:8321`) |
| `REDLINE_API_KEY` | web | yes | Tenant `rlk_` key the proxies inject server-side — never ships to browsers |
| `REDLINE_DEMO_LICENSE` | web | for proof mint | License enabling `POST /api/share` (`Feature.PROOF_OF_WORK_PAGES`) |
| `REDLINE_DASHBOARD_TOKEN` | web | yes in prod | Shared passphrase gating `/pipeline` + tenant-data proxies (`/api/assessments`, `/api/reports`, `/api/proposals`, `/api/share`) — exchanged at `/login` for an 8h HttpOnly cookie. Unset in production = permanently locked out (deny-by-default); unset in dev = open |
| `REDLINE_TEST_DSN` | tests | for live-PG suite | Enables `test_pg_integration` |

Secrets live only in the environment. API keys and invite tokens are
persisted as SHA-256 — plaintext is shown once at mint.

## Provision

```bash
# 1. Apply schema (idempotent)
python3 -m srv.run_pg --init-db --dsn "$REDLINE_DSN" --port 8321

# 2. Mint keys — capture stdout; plaintext is never stored or re-shown
python3 -m srv.provision mint --tenant <tenant-id> --scope tenant
python3 -m srv.provision mint --tenant platform --scope platform   # proposal library admin

# 3. Mint a share license (enables proof-of-work minting)
python3 -m srv.mint_license --features proof_of_work_pages
```

Revoke: `python3 -m srv.provision revoke --key-id <id>` — chained
`apikey.revoked` event lands first, reads deny immediately.

## Run

```bash
# API — hydrates engine state + re-verifies the audit chain on boot
python3 -m srv.run_pg --dsn "$REDLINE_DSN" --port 8321
#   (boot fails loudly on corrupt state — do not paper over it)

# Web
cd web && npm ci && npm run build && npm start   # serves :3000
```

Health check: `GET /healthz` → `{"status":"ok"}` (unauthenticated).

## Verify post-deploy

```bash
curl -sf https://api.<host>/healthz
curl -s -o /dev/null -w '%{http_code}' https://<host>/            # 200
curl -s -o /dev/null -w '%{http_code}' https://<host>/pipeline    # 200
# Auth boundary: no key must 401
curl -s -o /dev/null -w '%{http_code}' https://api.<host>/v1/assessments   # 401
```

Then walk `docs/DEMO.md` §3–5 end-to-end.

## Rollback

- Web: redeploy previous build — proxies are stateless.
- API: restart on the previous image/tag. On boot the store rehydrates
  engine state and **re-verifies the audit chain**; a chain that fails
  verification stops the boot — investigate, don't bypass.
- DB: schema is additive-only so far (`IF NOT EXISTS`); rolling back
  the API does not require schema rollback. Take a `pg_dump` before
  any future destructive migration.

## Backup & portability

- Postgres is the system of record — standard `pg_dump` schedule;
  `pg_dump -t audit_events` is the integrity-critical table.
- Any tenant can self-export canonically: engine records + checksums
  via the export path — usable for DR seed and exit-portability.
- Restore path: `pg_restore`, then boot the API — hydration +
  chain verification is the built-in integrity check.

## Monitoring hooks

- `GET /healthz` for liveness.
- Audit `verified` flag on `GET /v1/audit` — a false there is a
  page-worthy integrity signal, not a soft error.
- API logs are stdlib stderr — ship to the platform log sink.
