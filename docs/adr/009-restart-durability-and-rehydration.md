# ADR-009: Restart Durability — Store Read Path & Engine Rehydration

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
The store layer was write-through only: the API persisted everything
but booted an empty `Engine`. A restart mid-lifecycle meant assigned
assessments could no longer accept submissions — Postgres mirrored
writes without backing state. A pilot deployment must survive
restarts.

## Decision
- **`Store.load_state() -> StoredState`** — the protocol gains a full
  read: all proposals, assessments, submissions, reports, and audit
  events, with child rows ordered by `ordinal` to recover tuple order.
- **`planted_flaws` / `rubric_scores` gain `ordinal` columns** — the
  other child tables already had them; without one, `flaws`/`scores`
  tuple order is unrecoverable, and dataclass equality (e.g. the
  idempotent re-registration check in `register_proposal`) depends on
  it.
- **`Engine.hydrate(...)`** — loads records verbatim on an empty
  engine. Statuses are trusted from storage, but integrity is not:
  broken references (assessment→proposal, submission→assessment,
  report→assessment) and status inconsistency (`submitted`/`scored`
  without the corresponding artifact) raise `SchemaError`; and
  `AuditLog(events)` re-verifies the whole hash chain in its
  constructor. **Corrupt persisted state fails boot loudly — drifted
  state is never served.**
- **`_App` hydrates at construction** — `create_server` over any
  `Store` restarts mid-lifecycle transparently; `MemoryStore` gets the
  same read path for symmetry and wire-level restart tests.

## Consequences
- `srv.run_pg` deployments now survive restarts: hydrated engines
  accept submissions to pre-restart assessments, serve existing
  reports, and continue the audit chain with no re-genesis (verified
  end-to-end against live Postgres).
- Round-trip fidelity is exact — `text` timestamp columns (ADR-007)
  plus ordinals mean a rehydrated record is *equal* to the one
  written, and a forged/gapped chain in the DB fails boot.
- `db/schema.sql` remains apply-once DDL, not a migration system —
  `CREATE TABLE IF NOT EXISTS` does not alter existing tables; dev
  volumes are recreated on DDL changes. Real migrations land with
  provisioning.
