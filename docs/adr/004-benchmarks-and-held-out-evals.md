# ADR-004: Synthetic Benchmarks & Held-Out Evals

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
Day 3 requires the frontier core plus reproducible `benchmarks/` and
`evals/`. The brand-trust moat commits to transparent synthetic-vs-pilot
benchmarks; the evaluation methodology requires strict result tagging;
the proprietary-resources moat names held-out eval suites as a
defensible asset — so eval data must not contaminate tuning data.

## Decision
- **`benchmarks/corpus.py`**: the tuning corpus — three synthetic
  `FlawedProposal`s across freight/finance/compliance (one and two
  flaw variants) plus named candidate profiles (`strong`, `partial`,
  `formatting_only`, `ai_paster`) modeling the failure modes the
  product scores. Everything is fabricated → `ResultTag.SYNTHETIC`.
- **`benchmarks/run.py`**: runs the real engine end-to-end and emits a
  canonical-JSON report (per-case scores with flaw-id evidence,
  aggregate means, verified audit head digest). Committed
  `benchmarks/report.json` is the regression oracle; a test asserts
  byte equality with a fresh run.
- **`evals/suite.py`**: the held-out suite — different `library_key`s
  than the benchmark corpus (isolation enforced by test), labeled
  expected flaw detections and `directed_ai` values, including a
  labeled miss case so detection can actually fail.
- **`evals/run.py`**: fresh `Engine` per case, compares detected
  flaw-id sets vs. labels; emits precision/recall/F1 for flaw
  detection, `directed_ai` MAE, and exact-match rate. Committed
  `evals/report.json` is likewise test-pinned.

## Consequences
- Any change to schemas, rubric, or engine that alters output breaks
  the committed-report tests — drift is loud, not silent.
- Held-out metrics measure rubric detection fidelity, not model
  quality; LLM-assisted judging (when added) gets its own eval surface.
- Pilot/production results must never reuse these corpus items; new
  suites append alongside with their own `result_tag`.
