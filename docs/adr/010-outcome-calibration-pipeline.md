# ADR-010: Outcome-Calibration Pipeline — ATS Decisions to Calibration

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
The moat's second half is *outcome-calibrated hiring rubrics* —
linking edit performance to real hiring outcomes. `ee/calibration.py`
shipped Day 4 but was unreachable: nothing could record an `Outcome`
or invoke `calibrate` over persisted data. This wires the moat's
calibration loop into the service layer.

## Decision
- **`outcomes` table** — one terminal decision per assessment
  (`assessment_id` PK, upsert = latest write wins; the audit chain
  attests every write, so corrections stay honest). `tenant_id` is
  derived from the assessment at write time and indexed like every
  other tenant-scoped table.
- **`Store.put_outcome` / `list_outcomes`** — the port grows outcome
  persistence (`ee.calibration.Outcome` — `srv` may import `ee`; only
  `src/` is boundary-protected). Not part of `StoredState` — outcomes
  are calibration inputs, not engine state; rehydration doesn't need
  them.
- **`POST /v1/outcomes`** — records a decision. Order: unknown
  assessment → 404, license verified + `Feature.ATS_CALIBRATION`
  required (enterprise tier) → 403, tenant mismatch → 403, bad
  decision/schema → 400. Audit-first ordering (ADR-007): an
  `outcome.recorded` event is chained *before* the entity write so a
  failed write can't gap the chain.
- **`GET /v1/calibration?tag=<result_tag>&threshold=<f>`** — license-
  gated (`X-License` header); `tag` is *required* — the methodology
  forbids calibration results that can't state which data class they
  ran on (pilot/production never masquerade as synthetic). Returns the
  `CalibrationReport` over `engine.reports` × persisted outcomes.
- **License transport** — `X-License` header for both endpoints
  (`POST /v1/outcomes` also accepts `license` in the body, matching
  the share endpoint's convention). `now` stays caller-supplied with
  wall-clock default.

## Consequences
- The calibration loop is exercisable end-to-end with pilot data:
  score → ATS decision → calibrated separation metrics, all
  entitlement-gated and chain-attested.
- Deny-by-default holds: no license → 403; startup tier → 403
  (`ats_calibration` is enterprise-only); forged/expired → 403.
- Enterprise calibration is the first `srv` surface that serves a
  read-only `ee` computation — the closed-core boundary now spans
  license issuance, pack install, share minting, and calibration.
