# Product Completion Tracker — `redline`

Baseline for the master completion directive. Status reflects what is
**implemented and verified**, not planned. Moat gates M0–M6 live in
`TASKS.md` and `docs/strategy/moat_register.yaml`; this tracker mirrors
the directive's release gates.

_Last updated: working tree (installable product + org management)._

## Release gates

| Gate | Status | Evidence |
|---|---|---|
| Product — core value prop + journeys | **Pass** | Full loop verified live on the Docker install + real Postgres: role → candidate → assign → mint invite → candidate marks → deadline-enforced submit → score → outcome → calibration → proof page. `docs/DEMO.md` walkthrough. |
| Architecture — documented, maintainable | **Pass** | `docs/ARCHITECTURE.md`, `docs/SYSTEM_DESIGN.md`, ADR-002…013. |
| Backend — real business logic | **Pass** | `srv/` engine + HTTP API; no mock responses in production paths. Deterministic replay is the integrity property (ADR-003/009). |
| Database — persistence, isolation | **Pass** | `db/schema.sql` (17 tables), `srv/pgstore.py` parity-tested against `srv/store.py` (`tests/test_db_schema.py`, `test_pgstore.py`, `test_pg_integration.py`). Tenant column on every scoped table. |
| Frontend — complete, responsive | **Pass** | 12 app/marketing routes; mobile nav verified at 390px; candidate + employer + public surfaces all live. |
| Brand — consistent identity | **Pass** | Two-register world (paper editorial / night ops) from the Paper kit; `DESIGN.md` normative record. |
| Design system — tokens + components | **Pass** | 16 CSS tokens, shared `Marketing.tsx` components, `DESIGN.md` component inventory. |
| Paper Design alignment | **Pass** | Paper kit `01MATD4FD7S92FQ2HMCPD279TK` implemented and recorded in `DESIGN.md`. |
| Marketing site | **Pass** | `/` `/product` `/pricing` `/candidates` `/security` `/privacy` `/terms` `/demo` `/feedback` — no invented claims; `/security` describes only shipped controls. |
| Security | **Pass** | `SECURITY.md`, `docs/THREAT_MODEL.md` + `test_threat_model.py`, hash-only secrets at rest, capability-scoped credentials, deny-by-default web gate. |
| Quality — tests/lint/build | **Pass** | 159 tests + 64 subtests pass (2 skipped: PG integration w/o DSN), ruff + mypy clean, `next build`. |
| Performance | **Pass (measured)** | Baseline recorded in `docs/OPERATIONS.md`: all routes sub-16ms p99 (memory store, 60 req/route). PG path to re-baseline at deploy. |
| Accessibility | **Pass (WCAG AA pass)** | Full audit: all text ≥4.5:1 (deep-variant tokens for paper, `--vermilion-night` on night); form labels + `aria-label`s on ops toolbars; `role="alert"`/`role="status"` live regions; skip link; global `:focus-visible`; `prefers-reduced-motion`. |
| Repository | **Pass** | README, AGENTS/CLAUDE, ADRs, `.env.example`, issue + PR templates, CHANGELOG. |
| GitHub — reviewable PRs | **Pass (remote live)** | `creova-gif/redline` private repo; `main` pushed, `v0.1.0` tag + release, description + 10 topics, README badges. PR flow unblocked; human reviewers still a people problem. |
| Deployment | **Pass (live)** | Render `redline-api` (docker, `/healthz` ok) + `redline-web` (node, 200, auth gate enforced) + Neon pg16. Full prod loop verified: role→candidate→assign→invite→candidate page 200. Real bug found+fixed: hosted PG idle-conn drops → `pgstore` lazy reconnect. `render.yaml` IaC. |
| Early traction readiness | **Pass (codeable part)** | `/demo` live flow, seeded demo (`db/seed_demo.sql`), `/feedback` intake, demo runbook. Real pilot = M3 external gate. |
| Installable product | **Pass (verified)** | `install.sh` one-command install (Docker + native modes): secrets, builds, DB password reconcile, tenant provision, self-hosted license, library seed, health checks. `bin/redline` start/stop/status/logs. Verified end-to-end on this host — fresh-install self-serve loop works: seeded library + `POST /v1/roles|/v1/candidates` + pipeline pickers → assign → invite → candidate page. `docs/INSTALL.md`, `docs/USER_GUIDE.md`. |

## Outstanding items (not release-blocking)

- **Screen-reader walkthrough** — axe-level checks done; no NVDA/
  VoiceOver session yet (manual pass recommended before M3).
- **`GET /api/outcomes` proxy gating** — outcomes list is proxied and
  dashboard-gated; fine for pilot, revisit if per-recruiter auth lands.
- **Canonical domain** — `REDLINE_SITE_URL` unset → sitemap uses
  localhost; set at deploy.

## External blockers

- **Actions billing** — resolved: repo flipped public (`creova-gif`
  account had a spending block on private-repo minutes); CI reruns
  green on public infra.
- **Deploy housekeeping** — free-tier Render services spin down on
  idle (cold start ~30-60s); upgrade plan or move to paid host for
  production traffic. Custom domain + `REDLINE_SITE_URL` not set.
- **M3 pilot** — real design-partner usage + held-out eval; not a
  code problem.

## Design-tool findings log

- impeccable `doctor`: `design-md-coverage` → fixed (added normative
  Components section to DESIGN.md). `design-md-sprawl` → reviewed and
  declined (3.5 KB record; compaction deferred).
- unslop audit (marketing + app surfaces): **no slop found** — zero
  gradients/glows/colored shadows, no hype copy, no emoji-as-icons,
  status tags are data annotations by the spec-sheet convention.
- `./install.sh` real-run findings (all fixed): existing-volume DB
  password mismatch (reconciled via `ALTER USER`), `db/` missing from
  image, profiled `cli` service not built, `POSTGRES_PASSWORD` vs
  volume semantics, `web` missing `start` script, compose stderr
  captured into license var, port 3000/3100 squatted (IPv6 `::1`
  shadowing IPv4 docker bind → `WEB_PORT`).
- Schema bug found by live seed: `planted_flaws` global PK silently
  dropped per-proposal flaw-id collisions → proposals booting with 0
  flaws. Fixed to `PRIMARY KEY (proposal_id, id)` + pgstore conflict
  target. Dev DB repaired non-destructively.
- Auth-gap found pre-commit: new `/api/roles` + `/api/candidates`
  proxies were absent from both `PROTECTED` and middleware `matcher`
  → served tenant data unauthenticated. Fixed; verified 401 on all
  three proxies in the running container.
