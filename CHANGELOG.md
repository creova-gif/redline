# Changelog

All notable changes to `redline` are documented in this file.

## [Unreleased]
### Added
- Day 2 engine & audit: `src/engine.py` (deterministic assign → submit → score lifecycle with content-derived ids and rubric v1 scoring what candidates question, fix, and delegate to AI) and `src/audit.py` (append-only hash-chained audit log, tamper-evident and portably exportable). 21 new tests. See `docs/adr/003-engine-and-audit-trail.md`.
- Day 1 core: `src/schemas.py` (frozen dataclass domain model — tenants, roles, candidates, flawed proposals with 1–2 planted flaws, assessments, submissions with edit/comment/telemetry trails, rubric score reports tagged `synthetic|laboratory|pilot|production`) and `src/export.py` (deterministic canonical-JSON tenant export with per-record SHA-256 checksums, tenant-isolation enforcement, tamper detection on parse). 20 contract tests. See `docs/adr/002-day1-schemas-and-portable-exports.md`.
- Build-ready repository scaffolding: `pyproject.toml`, `CONTRIBUTING.md`, `CHANGELOG.md`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `docs/adr/`, and unit-tested `src/core.py`.
- Full governance & moat pack (`README.md`, `PROJECT_SPEC.md`, `TASKS.md`, `docs/MOAT.md`, `docs/THREAT_MODEL.md`, `docs/strategy/moat_register.yaml`, and `docs/word/redline-build-spec.docx`).
