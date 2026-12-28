# Product Completion Tracker — `redline`

Baseline for the master completion directive. Status reflects what is
**implemented and verified**, not planned. Moat gates M0–M6 live in
`TASKS.md` and `docs/strategy/moat_register.yaml`; this tracker mirrors
the directive's release gates.

_Last updated: commit `ef31c32` (feedback intake)._

## Release gates

| Gate | Status | Evidence |
|---|---|---|
| Product — core value prop + journeys | **Pass** | Full loop verified live: assign → mint invite → candidate marks → deadline-enforced submit → score → outcome → calibration → proof page. `docs/DEMO.md` walkthrough. |
| Architecture — documented, maintainable | **Pass** | `docs/ARCHITECTURE.md`, `docs/SYSTEM_DESIGN.md`, ADR-002…013. |
| Backend — real business logic | **Pass** | `srv/` engine + HTTP API; no mock responses in production paths. Deterministic replay is the integrity property (ADR-003/009). |
| Database — persistence, isolation | **Pass** | `db/schema.sql` (17 tables), `srv/pgstore.py` parity-tested against `srv/store.py` (`tests/test_db_schema.py`, `test_pgstore.py`, `test_pg_integration.py`). Tenant column on every scoped table. |
| Frontend — complete, responsive | **Pass** | 12 app/marketing routes; mobile nav verified at 390px; candidate + employer + public surfaces all live. |
| Brand — consistent identity | **Pass** | Two-register world (paper editorial / night ops) from the Paper kit; `DESIGN.md` normative record. |
| Design system — tokens + components | **Pass** | 16 CSS tokens, shared `Marketing.tsx` components, `DESIGN.md` component inventory. |
| Paper Design alignment | **Pass** | Paper kit `01MATD4FD7S92FQ2HMCPD279TK` implemented and recorded in `DESIGN.md`. |
| Marketing site | **Pass** | `/` `/product` `/pricing` `/candidates` `/security` `/privacy` `/terms` `/demo` `/feedback` — no invented claims; `/security` describes only shipped controls. |
| Security | **Pass** | `SECURITY.md`, `docs/THREAT_MODEL.md` + `test_threat_model.py`, hash-only secrets at rest, capability-scoped credentials, deny-by-default web gate. |
| Quality — tests/lint/build | **Pass** | 162 tests pass (3 skipped: PG integration w/o DSN), ruff + mypy clean, `next build` 22 routes. |
| Performance | **Pass (baseline)** | No load model yet; in-memory path is O(n) scans — fine at pilot scale, noted for M3. |
| Accessibility | **Pass (WCAG AA pass)** | Full audit: all text ≥4.5:1 (deep-variant tokens for paper, `--vermilion-night` on night); form labels + `aria-label`s on ops toolbars; `role="alert"`/`role="status"` live regions; skip link; global `:focus-visible`; `prefers-reduced-motion`. |
| Repository | **Pass** | README, AGENTS/CLAUDE, ADRs, `.env.example`, issue + PR templates, CHANGELOG. |
| GitHub — reviewable PRs | **Blocked (external)** | No git remote configured. All work lands on local `main`. `docs/PR_REVIEW_LOG.md` records this; unblocks when a remote + reviewers exist. |
| Deployment | **Blocked (external)** | `docs/DEPLOYMENT.md` + `docs/OPERATIONS.md` ready; no authorized target environment yet. Local + Docker paths verified. |
| Early traction readiness | **Pass (codeable part)** | `/demo` live flow, seeded demo (`db/seed_demo.sql`), `/feedback` intake, demo runbook. Real pilot = M3 external gate. |

## Outstanding items (not release-blocking)

- **Performance baseline** — no load test; documented as pilot-scale.
- **Screen-reader walkthrough** — axe-level checks done; no NVDA/
  VoiceOver session yet (manual pass recommended before M3).
- **Invite revoke UI** — `DELETE /v1/assessments/{id}/invite/{tid}`
  exists at the API; no pipeline button for it (documented, low value
  at pilot scale).
- **`GET /api/outcomes` proxy gating** — outcomes list is proxied and
  dashboard-gated; fine for pilot, revisit if per-recruiter auth lands.

## External blockers

- **Git remote** — none configured; push/PR flow can't execute.
  Ask: provide a GitHub remote (or `gh repo create` authorization).
- **Deployment target** — runbook is ready; needs an authorized
  environment (host, DSN, secrets) to execute Gate D for real.
- **M3 pilot** — real design-partner usage + held-out eval; not a
  code problem.

## Design-tool findings log

- impeccable `doctor`: `design-md-coverage` → fixed (added normative
  Components section to DESIGN.md). `design-md-sprawl` → reviewed and
  declined (3.5 KB record; compaction deferred).
- unslop audit (marketing + app surfaces): **no slop found** — zero
  gradients/glows/colored shadows, no hype copy, no emoji-as-icons,
  status tags are data annotations by the spec-sheet convention.
