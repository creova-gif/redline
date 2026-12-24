# Contributing to Redline (`redline`)

## Core Invariants
1. **Closed-core commercial boundary.** Keep customer records portable via open exports and enforce strict tenant isolation across all endpoints.
2. **Deterministic before probabilistic.** Core validation, safety gates, and audit trails must be deterministic and testable without live external LLM calls.
3. **Honest evaluations.** Tag every benchmark and eval result strictly as `synthetic`, `laboratory`, `pilot`, or `production`.
4. **Zero hardcoded secrets.** Load all keys and credentials from environment variables or a KMS.

## Verification Gates
- `python3 -m unittest discover -s tests` (or `pytest -q`)
- Keep `docs/strategy/moat_register.yaml` and `TASKS.md` updated when promoting gates (`M1 -> M2`).
