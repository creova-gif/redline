# ADR-007: Service Layer — stdlib API, Store Port, Postgres Path

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
M2→M3 requires wiring editor submissions into engine ingestion: an
API plus Postgres persistence. ADR-001 keeps the core stdlib-only and
ADR-003 keeps the engine pure/in-memory — so the service surface must
be additive, not invasive, and persistence must be a boundary the
engine never sees.

## Decision
- **`srv/`** — a new package at the level of `ee/` (outside `src/`
  core), containing the service layer.
- **`srv/api.py`** — stdlib `http.server` JSON API. The engine stays
  pure: handlers parse wire documents through `from_dict`, call
  engine methods with caller-supplied timestamps (`X-Actor` header for
  attribution), and write results through a `Store`. Routes:
  - `POST /v1/proposals` — `{record, at}` envelope; platform assets.
  - `POST /v1/assessments` — assign; engine `stable_id` derives ids.
  - `POST /v1/submissions` — **ingest**: reject cross-tenant
    submissions (403) before the engine, `submit → score` in one call,
    return the `ScoreReport` (201). Engine lifecycle violations map to
    409, parse/schema failures to 400, unknown ids to 404.
  - `GET /v1/assessments[/{id}]`, `GET /v1/reports/{id}`,
    `GET /healthz`.
  - `MemoryStore` default → `python -m srv.api` runs the full product
    loop with zero third-party packages.
- **`srv/store.py`** — the write-through `Store` port:
  `put_proposal/put_assessment/put_submission/put_report/append_audit`.
  Org rows (tenants/roles/candidates) are deliberately excluded: the
  engine only sees their ids, and in Postgres they are seeded
  provisioning data (`db/seed_demo.sql`) — FK enforcement is the
  database's job.
- **`srv/pgstore.py` + `srv/run_pg.py`** — psycopg-backed store.
  `psycopg` imports at `pgstore` top level and is only reachable via
  `run_pg` (`python -m srv.run_pg --dsn ... [--init-db]`), keeping
  `srv.api` importable with zero deps. `schema.sql` gained
  `IF NOT EXISTS` so `--init-db` is rerunnable; `put_assessment`
  upserts status because submissions/scores mutate it.
- **`web/app/api/`** — Next route handlers proxying browser ↔ API
  (`POST /api/submissions`, `GET /api/assessments`), so
  `REDLINE_API_URL` stays server-side. The Editor fetches the open
  demo assessment on mount and "Submit to engine" returns the live
  `ScoreReport`.
- **Audit write-through** — after each engine call the API slices new
  `AuditEvent`s and persists them; the same hash chain that exists in
  memory lands in `audit_events` (`seq`, `prev_digest`, `digest`).

## Consequences
- The full product loop now runs over HTTP: proposal → assign →
  submit → score, with the committed web fixture scoring 1.0 across
  all rubric dimensions.
- `test_api.py` exercises the real wire (threaded server + urllib);
  `test_pgstore.py` pins SQL shape via a recording fake connection,
  gated on the optional `psycopg` driver.
- Live-Postgres integration tests (real `psycopg.connect`) are a
  follow-up — they need a compose/testcontainer DB, which lands with
  the pilot environment.
