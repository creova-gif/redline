# ADR-002: Day 1 Core Schemas & Portable Export Format

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
Day 1 requires core schemas, portable exports, and deterministic contract
tests. The threat model mandates open, portable exports of all customer
records and strict tenant isolation; ADR-001 mandates the core run
locally with no external credentials or proprietary dependencies. The
evaluation methodology requires every measured result tagged
`synthetic | laboratory | pilot | production`.

## Decision
- **`src/schemas.py`**: stdlib-only frozen dataclasses + str enums. No
  pydantic or other third-party runtime deps. Contracts enforced in
  `__post_init__` (non-empty ids, enum types, span bounds, 1–2 planted
  flaws per proposal per the primary wedge, unique flaw/dimension ids,
  rubric score bounds).
- **Tenant model**: `Tenant` is the root customer record; `Role`,
  `Candidate`, `Assessment`, `Submission`, `ScoreReport` are
  tenant-scoped via `tenant_id` (`TenantScopedRecord` union).
  `FlawedProposal`/`PlantedFlaw` are platform assets (proprietary-
  resources moat) — referenced by key, never exported.
- **Telemetry privacy**: `TelemetryEvent` stores `payload_hash` only;
  raw AI prompt/paste text is never persisted in core records.
- **`src/export.py`**: canonical JSON (sorted keys, tight separators,
  UTF-8). `ExportBundle` = manifest (`format_version`, `schema_version`,
  counts, per-record SHA-256 checksums keyed `Type:id`) + records.
  `export_tenant` is pure (caller supplies `exported_at`), sorts records
  deterministically, excludes platform assets, and raises
  `SchemaError` on cross-tenant records. `ExportBundle.from_bytes`
  re-verifies stored checksums on parse, so tampered or truncated
  documents are rejected.

## Consequences
- Exports are byte-for-byte reproducible — diffable, attestable, and
  safe to hand to customers for the portability guarantee.
- Adding a tenant-scoped record type means extending
  `TenantScopedRecord`, `Record`, and `_SUB_TYPES`; serialization and
  export pick it up automatically.
- Nested-type coercion is explicit (`_SUB_TYPES`), so schema changes
  must update the hint map; contract tests catch drift.
- Verification of platform assets (flaw library correctness) is out of
  scope for Day 1 and lands with the Day 2 engine.
