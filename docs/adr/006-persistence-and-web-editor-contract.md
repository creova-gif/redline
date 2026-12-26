# ADR-006: PostgreSQL Persistence Layout & TS↔Python Wire Contract

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
The M2→M3 track (pilot-readiness) needs two things the in-memory core
does not provide: a durable store for tenant data, and the
candidate-facing editor that produces `Submission` payloads. ADR-001
fixes the stack split — stdlib-only Python core, TypeScript surface —
which means the schema contract exists in two languages and must be
pinned in both directions.

## Decision
- **`db/schema.sql`** — PostgreSQL 16 DDL mirroring every record type
  in `src/schemas.py` plus the `src/audit.py` chain. Conventions:
  - One table per record; child collections (`planted_flaws`,
    `edits`, `comments`, `telemetry_events`, `rubric_scores`) are
    separate tables with `ordinal` preserving submission order.
  - `Span` fields flatten to `anchor_start`/`anchor_end` column pairs;
    `Edit.before`/`after` rename to `before_text`/`after_text`
    (`before`/`after` are SQL keywords).
  - `tenant_id` is a real FK column on every tenant-scoped table with
    a `<table>_tenant_idx` index; `flawed_proposals` deliberately has
    no `tenant_id` — the flaw library is platform IP (ADR-002).
  - `audit_events` stores `seq`, `prev_digest`, `digest` so the hash
    chain survives persistence unchanged.
  - Parity is enforced by `tests/test_db_schema.py`: dataclass fields
    are diffed against parsed DDL columns (with explicit
    `SCALAR_ONLY`/`SPAN_FIELDS`/rename exceptions), orphan tables are
    rejected, and the tenant-index + no-tenant-on-proposals invariants
    are asserted.
- **`web/`** — Next.js 15 + React 19 candidate editor MVP:
  - `lib/schema.ts` mirrors the Python wire types;
    `lib/submission.ts` (`OpsAccumulator`) builds `Submission` JSON —
    selection→comment, selection→replace/delete edits, and AI
    telemetry whose payload is SHA-256 hashed client-side so raw
    prompt text never leaves the browser (THREAT_MODEL contract).
  - `app/Editor.tsx` renders a fixture `FlawedProposal`, captures
    selection spans as character offsets into `body`, accumulates ops,
    and emits/downloads the submission document.
  - `scripts/emit_fixture.ts` regenerates
    `test/fixture.submission.json` through the same `OpsAccumulator`
    code path the browser uses — the fixture is generated, not
    hand-written.
- **Contract pinned in both directions** — `tests/test_web_contract.py`:
  - the committed TS-emitted fixture must parse through
    `from_dict` into a valid `Submission` (payload hashes 64-hex);
  - every TS interface's field names must equal the dataclass fields
    (minus the `"type"` tag, which Python derives from the class);
  - every TS string-union enum must equal the Python enum value set.
  Drift on either side fails CI.

## Consequences
- Schema changes now have three surfaces to keep in sync
  (`src/schemas.py`, `db/schema.sql`, `web/lib/schema.ts`); the two
  parity test files make the sync obligation executable rather than
  documented.
- The fixture is a committed reproducibility oracle: CI regenerates it
  via `tsx` and diffs, and pytest parses it — both directions must
  stay byte-compatible.
- The editor is a capture surface only: it produces `Submission`
  documents; ingestion/scoring remain server-side engine
  responsibilities. No persistence calls exist in `web/` yet — wiring
  `db/schema.sql` to a live Postgres is the next step.
