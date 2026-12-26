# ADR-003: Deterministic Engine & Hash-Chained Audit Trail

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
Day 2 requires the primary execution engine and an audit trail. The
threat model demands deterministic verification gates on high-stakes
actions; the process-power moat depends on deterministic domain
execution and verified failure handling; scoring must be reproducible
so benchmark claims (synthetic → pilot → production) survive scrutiny.

## Decision
- **`src/engine.py`**: in-memory deterministic state machine —
  `register_proposal → assign → submit → score`. No I/O, no clock, no
  randomness: all timestamps and actor ids are caller-supplied.
- **Content-derived ids**: `stable_id(prefix, *parts)` =
  `sha256(parts)[:16]`. Identical inputs reproduce identical state;
  collisions surface as explicit duplicate-assignment errors rather
  than silent overwrites.
- **Lifecycle enforcement**: proposals dedupe by id and
  `(library_key, version)`; submissions only while an assessment is
  `ASSIGNED`/`IN_PROGRESS`; scoring only after `SUBMITTED`. Illegal
  transitions raise `EngineError`, never mutate.
- **Rubric v1** (deterministic, evidence-carrying):
  - `questioned` — share of planted flaws overlapped by ≥1 comment.
  - `fixed` — share overlapped by ≥1 content-changing edit.
  - `directed_ai` — 0 / 0.5 / 1.0 from AI telemetry vs. applied edits.
- **`src/audit.py`**: append-only hash-chained log. Each event's digest
  commits to its fields plus the previous digest (genesis = 64 zeros);
  `verify()` detects forged, dropped, or reordered events; `to_bytes`/
  `from_bytes` give a portable, self-verifying export.

## Consequences
- Same inputs → same ids, same scores, same audit digests: the whole
  run is replayable, which is what makes eval claims gradeable.
- The engine is persistence-agnostic; Postgres 16 lands as a storage
  adapter without touching scoring semantics.
- Rubric v1 is deliberately crude (span-overlap based). Richer judging
  (semantic fix equivalence, LLM-assisted rubric dimensions) belongs to
  the eval layer — and must stay behind deterministic gates for
  high-stakes actions.
