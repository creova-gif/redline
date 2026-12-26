# `ee/` — Commercial Surface (closed-core)

Enterprise features for redline, gated behind license entitlements
(`ee/license.py`). `src/` must never import from this package — the
boundary is enforced by `tests/test_threat_model.py`.

| Module | Feature | Entitlement |
| :--- | :--- | :--- |
| `ee/license.py` | Offline HMAC license tokens, tiers, `require_feature` | — |
| `ee/packs.py` | `DomainPack` domain-verified flawed proposals | `domain_verified_packs` (Enterprise) |
| `ee/calibration.py` | ATS outcome ↔ rubric score separation | `ats_calibration` (Enterprise) |
| `ee/training.py` | Customer-data reuse gate (consent-scoped) | — (always-on control) |

License tokens are `b64url(payload).hmac_sha256`; the vendor secret
comes from deployment configuration, never from this repo. Every `/ee`
mutation commits to the same hash-chained audit log as core actions.
