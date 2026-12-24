# ADR-001: Core Architecture & Licensing Boundary for Redline

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
`redline` starts as a greenfield build mapped to a16z Big Ideas 2027. It requires a clear licensing boundary, deterministic verification gates, and portable customer exports from Day 1.

## Decision
- **License model:** `closed-core`
- **Target stack:** TypeScript (Next.js collaborative diff & comment editor), Python (rubric evaluator, AI-collaboration telemetry), PostgreSQL 16
- Enforce strict separation between core runtime (`src/`) and commercial/enterprise features (`ee/` where applicable), verified by CI.

## Consequences
- Teams can run and test core logic locally without external credentials or proprietary dependencies.
- Enterprise deployments layer behind explicit configuration and license gates.
