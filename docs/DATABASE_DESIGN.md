# Database Design — `redline`

Source of truth: `db/schema.sql` (idempotent `CREATE TABLE IF NOT
EXISTS`; apply via `srv/run_pg.py --init-db` or `psql -f`).
Runtime access goes only through `srv/pgstore.py`, which mirrors the
`Store` protocol in `srv/store.py`; field-level parity is enforced by
`tests/test_db_schema.py`.

## Entities

| Table | Purpose | Scoped by |
|---|---|---|
| `tenants` | customer orgs | — |
| `roles` | hiring roles per tenant | `tenant_id` |
| `candidates` | people being assessed | `tenant_id` |
| `flawed_proposals` | shared proposal library (cross-tenant) | — |
| `planted_flaws` | ground truth per proposal | `proposal_id` |
| `assessments` | assignment of proposal → candidate | `tenant_id`, `candidate_id` |
| `submissions` | sealed candidate work | `tenant_id` |
| `edits` | candidate edit ops (append-only) | `submission_id` |
| `comments` | candidate comments on the doc | `submission_id` |
| `telemetry_events` | hashed AI-usage signals | `submission_id` |
| `score_reports` | deterministic scoring output | `tenant_id` |
| `rubric_scores` | per-rubric line items | `report_id` |
| `outcomes` | hire/no-hire decisions (calibration input) | `tenant_id` |
| `api_keys` | `rlk_` keys — SHA-256 digests only | `tenant_id` |
| `candidate_tokens` | `rlc_` invites — digests, status, `due_at` | `assessment_id` |
| `feedback` | pilot feedback intake | `tenant_id` (nullable) |
| `audit_events` | hash-chained event log — **the spine** | `tenant_id`, global `seq` |

## Design rules

1. **Tenant isolation is structural.** Every tenant-owned table has
   `tenant_id` and a `*_tenant_idx` index. Queries in `pgstore.py`
   filter on it; routes filter again at the engine layer (defense in
   depth — verified by scoping tests).

2. **Secrets are digests, never plaintext.** `api_keys.key_digest` and
   `candidate_tokens.token_digest` store SHA-256 only. A DB dump leaks
   no usable credential.

3. **Append-only where integrity matters.** `audit_events`,
   `edits`, `telemetry_events` are write-once. `candidate_tokens` is
   the exception — `status`/`used_at`/`revoked_at` mutate (mint →
   used/revoked lifecycle).

4. **The audit chain is global on purpose.** `seq` is one sequence
   across tenants: seq gaps in a tenant's filtered view *prove* other
   tenants wrote without revealing what. `prev_digest` links the chain;
   `digest` commits to the whole event body.

5. **JSON payloads for evolving shapes.** Opaque blobs (`payload`,
   `doc`, `ops`, `telemetry`) stay JSON text — the schema is the
   dataclass contract, not the column list. Parity tests keep the two
   honest.

6. **Timestamps are claims.** `at`/`submitted_at`/`due_at` columns
   record caller-declared or ingest-declared times; enforcement
   (`due_at`) happens on server wall-clock at ingest only.

## Indexes

One index per access pattern that exists today — tenant-scoped lists
(`*_tenant_idx`), proposal→flaws joins (`planted_flaws_proposal_idx`),
assessment→tokens (`candidate_tokens_assessment_idx`),
candidate→assessments (`assessments_candidate_idx`). No speculative
indexes.

## Migrations

Idempotent bootstrap only (`CREATE TABLE IF NOT EXISTS` +
`CREATE INDEX IF NOT EXISTS`) — safe to re-run, and `run_pg.py
--init-db` applies it. There is no versioned migration tool yet:
the schema has been additive so far, and the parity test
(`test_db_schema.py`) is the drift guard. When a destructive or
reordering change is needed, introduce a `schema_migrations` table —
documented as a known gap for M3.

## Backup & recovery

- Postgres: standard `pg_dump` schedule is the deployment's job —
  `docs/OPERATIONS.md` has the recommended cadence.
- Logical recovery: `audit_events` + snapshots suffice to rehydrate
  engine state (ADR-009); `test_hydrate.py` exercises the path.
- Portability (a product promise): score reports, submissions and
  audit trails export as JSON via the API — no vendor lock-in
  (`docs/MOAT.md`).
