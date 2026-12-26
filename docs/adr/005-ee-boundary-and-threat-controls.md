# ADR-005: `/ee` License Boundary & Threat-Model Controls

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
Day 4 requires the commercial `/ee` boundary and THREAT_MODEL
mitigations in code. ADR-001 commits to a closed-core split verified by
CI: core (`src/`) must run with no commercial dependency, and
enterprise surfaces activate only behind explicit configuration and
license gates.

## Decision
- **`ee/license.py`**: offline license tokens —
  `b64url(canonical_payload).hmac_sha256`. No network calls, no
  third-party deps; the signing secret lives in deployment config,
  never in the repo. `Tier` → `Feature` entitlement map:
  startup gets proof-of-work pages; enterprise gets everything.
  `require_feature` gates every `/ee` operation.
- **`ee/packs.py`**: `DomainPack` — domain-verified `FlawedProposal`
  bundles carrying `verified_by` + `evidence`. `install_pack` is
  entitlement-gated, conflict-checked before mutation (atomic), and
  commits an `ee.pack.installed` audit event.
- **`ee/calibration.py`**: ATS `Outcome`s joined to `ScoreReport`s →
  hired-vs-rejected score separation + threshold accuracy. Gated on
  `ATS_CALIBRATION`; `result_tag` is required so pilot/production
  results are labeled honestly.
- **`ee/training.py`**: the data-reuse gate. `synthetic`/`laboratory`
  artifacts pass freely; `pilot`/`production` require a recorded,
  tenant-scoped `TrainingConsent` — deny by default.
- **Boundary enforcement by test** (`tests/test_threat_model.py`):
  - no `import ee` anywhere in `src/` (regex over source);
  - no hardcoded secrets (AWS/GitHub/OpenAI/Slack key formats, private
    key blocks, password literals) in shipped code;
  - engine-derived records export per-tenant with no cross-leak, and
    mixed-tenant export input raises `SchemaError`.

## Consequences
- The closed-core boundary is executable: adding an `ee` import inside
  `src/` breaks CI immediately.
- License verification is deterministic and offline; rotation = new
  secret + new tokens, no schema change.
- Enterprise data (verified packs, calibration) flows through the same
  audit chain and portable-export machinery as core — moat features
  inherit the trust controls rather than bypassing them.
