# Changelog

All notable changes to `redline` are documented in this file.

## [Unreleased]
### Added
- Day 4 `/ee` boundary & threat controls: `ee/license.py` (offline HMAC license tokens, startup/enterprise entitlements), `ee/packs.py` (domain-verified flaw packs, entitlement-gated atomic install + audit), `ee/calibration.py` (ATS outcome calibration), `ee/training.py` (consent-scoped data-reuse gate). Boundary enforced by tests: no `ee` imports in `src/`, hardcoded-secret scan, tenant-isolation export checks. See `docs/adr/005-ee-boundary-and-threat-controls.md`.
- Day 3 benchmarks & held-out evals: `benchmarks/` (synthetic multi-domain corpus, four candidate profiles, deterministic runner emitting committed `report.json` with verified audit digest) and `evals/` (held-out suite with expert labels, detection precision/recall/F1, `directed_ai` MAE, exact-match rate). Committed reports are test-pinned for byte-exact reproducibility; all results tagged `synthetic`. See `docs/adr/004-benchmarks-and-held-out-evals.md`.
- Day 2 engine & audit: `src/engine.py` (deterministic assign → submit → score lifecycle with content-derived ids and rubric v1 scoring what candidates question, fix, and delegate to AI) and `src/audit.py` (append-only hash-chained audit log, tamper-evident and portably exportable). 21 new tests. See `docs/adr/003-engine-and-audit-trail.md`.
- Day 1 core: `src/schemas.py` (frozen dataclass domain model — tenants, roles, candidates, flawed proposals with 1–2 planted flaws, assessments, submissions with edit/comment/telemetry trails, rubric score reports tagged `synthetic|laboratory|pilot|production`) and `src/export.py` (deterministic canonical-JSON tenant export with per-record SHA-256 checksums, tenant-isolation enforcement, tamper detection on parse). 20 contract tests. See `docs/adr/002-day1-schemas-and-portable-exports.md`.
- Build-ready repository scaffolding: `pyproject.toml`, `CONTRIBUTING.md`, `CHANGELOG.md`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `docs/adr/`, and unit-tested `src/core.py`.
- Full governance & moat pack (`README.md`, `PROJECT_SPEC.md`, `TASKS.md`, `docs/MOAT.md`, `docs/THREAT_MODEL.md`, `docs/strategy/moat_register.yaml`, and `docs/word/redline-build-spec.docx`).
