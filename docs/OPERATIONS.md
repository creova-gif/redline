# Operations — `redline`

Run and keep running. `docs/DEPLOYMENT.md` is the deploy runbook;
this is the day-2 reference: env, health, logs, backup, rollback.

## Processes

| Process | Command | Port |
|---|---|---|
| engine (memory) | `python3 -u -m srv.api --bootstrap tenant:demo-tenant --bootstrap platform --port 8321` | 8321 |
| engine (Postgres) | `python3 -u -m srv.run_pg --dsn "$REDLINE_DSN" --init-db --bootstrap … --port 8321` | 8321 |
| web | `cd web && npm run build && npm start` | 3000 |

`-u` matters: bootstrap key material prints to stdout and is
line-buffered otherwise. Bootstrap prints each `rlk_` plaintext
**once** — capture it into a secret store, never into a repo file.

## Environment

See `.env.example` for the full surface with comments.

| Var | Required | Effect |
|---|---|---|
| `REDLINE_API_SECRET` | prod | signs licenses + share tokens; unset → insecure dev mode |
| `REDLINE_DSN` | prod | Postgres; unset → in-memory (state lost on restart) |
| `REDLINE_API_URL` | web | engine base URL (default `localhost:8321`) |
| `REDLINE_API_KEY` | web | `rlk_` tenant key the proxies inject |
| `REDLINE_DASHBOARD_TOKEN` | web prod | passphrase for `/pipeline` + gated proxies; deny-by-default |
| `REDLINE_DEMO_LICENSE` | web | license for share/outcomes proxy calls |
| `REDLINE_TEST_DSN` | tests | enables `test_pg_integration.py` (skips without it) |

## Health & monitoring

| Signal | Where | Alert posture |
|---|---|---|
| liveness | `GET /healthz` → `200` | down = page |
| chain integrity | `GET /v1/audit` → `verified` | `false` = investigate immediately |
| chain growth | `chain_length` in same doc | stalled on a busy tenant = replay/write failure |
| engine up, web 502 | proxy responses | engine process/dead upstream |
| dashboard 401s | web logs | brute-force on `/login` (shared passphrase — watch it) |

There is no metrics endpoint yet — monitoring is HTTP probes on the
two signals above plus process supervision.

### Baseline (memory store, 60 requests/route, local)

| Route | p50 | p99 |
|---|---|---|
| `GET /healthz` | 1.1 ms | 15.0 ms |
| `GET /v1/proposals` | 0.8 ms | 6.0 ms |
| `GET /v1/assessments` | 0.7 ms | 2.0 ms |
| `GET /v1/audit` | 0.7 ms | 1.9 ms |
| `GET /v1/feedback` | 0.6 ms | 3.3 ms |
| `POST /v1/feedback` | 0.7 ms | 2.5 ms |

Pilot-scale is comfortably sub-20ms p99. The Postgres path adds a
round-trip per write; re-baseline there before a real deployment.

## Logs

- Engine: stdout/stderr (structured `ApiError` JSON to clients;
  unhandled exceptions → 500 + traceback on stderr). Ship stdout to
  your log aggregator.
- Web: Next.js server logs; proxy failures surface as 502 to the
  client and a logged upstream error.

## Backup & recovery

- **Postgres:** `pg_dump` on a schedule is the deployment's job —
  recommended: daily full + WAL archiving; retention per customer
  agreement. `audit_events` is the integrity spine — prioritize it.
- **State rebuild:** engine state rehydrates from tables + audit tail
  (ADR-009, `test_hydrate.py`). A restore is: apply schema → load dump
  → boot → confirm `GET /v1/audit` reports `verified:true`.
- **Portability:** score reports, submissions, audit trail export as
  JSON via the API — customer data is never locked in.

## Rollback

- Schema is additive and idempotent (`CREATE … IF NOT EXISTS`) —
  rolling back code never requires a destructive migration at pilot
  stage.
- Deploy rollback: pin the previous commit, redeploy both processes,
  re-run `docs/DEPLOYMENT.md`'s smoke sequence (healthz → invite →
  submit → report → audit `verified`).

## Incident notes

- **Stale dev process on :8321/:3421** — leftover `srv.api`/`next dev`
  processes cause confusing 401s and build contention. `lsof -i` the
  port before debugging auth.
- **Bootstrap keys lost** — they're digests at rest; if plaintext is
  lost, mint a new key via `--bootstrap` or `srv/provision.py` (keys
  are replaceable; `REDLINE_API_SECRET` rotation is the expensive one).
