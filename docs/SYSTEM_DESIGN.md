# System Design — `redline`

Requirements, decisions, and trade-offs. Complements
`docs/ARCHITECTURE.md` (the map) with the *why* (the reasoning).

## Requirements

| Requirement | Where it lands |
|---|---|
| Score judgment, not polished output | deterministic scoring engine; planted flaws + rubric |
| Prove integrity to skeptical partners | hash-chained audit log, self-verifiable (`/v1/audit`) |
| Zero-friction candidate experience | `rlc_` invite token = the whole credential; no accounts |
| Tenant isolation | `tenant_id` column + key-bound filtering on every scope |
| Survive restart | event sourcing → replay; Postgres parity with memory |
| Closed-core monetization | license-gated features (share pages, calibration) |
| Pilot-scale ops | two processes + Postgres; no infra beyond that |

## Key decisions

### 1. Event-sourced deterministic engine (ADR-003)

**Decision:** every mutation is an `audit_events` row carrying
`seq`, `prev_digest`, and `sha256(canonical(body))`. State = fold
over events.

**Why:** the product's credibility *is* its claim that submissions
are sealed and scores are reproducible. An append-only digest chain
makes tampering detectable by construction, and determinism makes the
"re-walk it yourself" verification real rather than ceremonial.

**Trade-off:** timestamps in events are claims, not truth — resolved
by enforcing wall-clock policy only at ingest, never in replay.

### 2. Two-store protocol with parity tests (ADR-006)

**Decision:** `srv/store.py` defines a `Store` protocol;
`MemoryStore` (dev/tests) and `PgStore` (production) implement it.
`tests/test_db_schema.py` enforces field-level parity between the
dataclass records and `db/schema.sql`.

**Why:** keeps the engine dependency-free for development while the
production path is real Postgres — one code path, two backends, and
the parity test is the contract that stops drift.

**Trade-off:** new record types must touch three places (dataclass,
SQL, parity map) — accepted friction, enforced by the test.

### 3. Capability-scoped credentials (ADR-011/012)

**Decision:** three credential classes, each pinned to a capability —
`rlk_` API keys (tenant or platform scope), `rlc_` invite tokens (one
assessment, one candidate journey), share tokens (one public report).
All stored as SHA-256 digests; plaintext shown once at mint.

**Why:** the candidate path needs *no account system* — the token is
the auth and the routing. Employers get keyed routes; partners get a
read path that needs no key at all (`/v1/share`, `/v1/audit` is keyed).

**Consequence:** there is no user/session model in the engine — a
deliberate non-goal. The web dashboard gate (`REDLINE_DASHBOARD_TOKEN`
→ expiring HttpOnly cookie) is a per-deployment passphrase, not IAM;
documented as pilot-grade.

### 4. Redaction by construction (ADR-002)

**Decision:** the candidate-facing doc type literally has no
`flaws`/`tenant_id`/`ground_truth` fields, and `candidate_submit`
injects `tenant_id` server-side when omitted.

**Why:** the cheapest leak to prevent is the one the type system can't
express. Employers see flaws because they're the flaw audience;
candidates get a doc that cannot carry them.

### 5. License-gated features, one deployment secret (ADR-005)

**Decision:** `REDLINE_API_SECRET` signs license tokens
(`X-License`) and share tokens. Features `PROOF_OF_WORK_PAGES` and
`ATS_CALIBRATION` refuse without a valid license.

**Why:** honest closed-core boundary — the EE surface is small,
declared, and enforced server-side.

**Trade-off:** one secret signs two things; acceptable for a single
deployment, flagged for rotation if the EE surface grows.

## Consistency model

- Single-writer: `app.lock` serializes the route dispatch (the engine
  is in-process). Postgres is the durable store, not a coordination
  point.
- Reads are snapshot-consistent within a request; no transactions
  span routes.
- The audit chain is the source of truth for ordering — `seq` is
  monotonic across all tenants.

## Scaling posture (deliberately modest)

Pilot scale: one engine process + one web process + Postgres is the
reference deployment. The O(n) in-memory scans (`list_outcomes`,
assessment filters) are fine at this scale; index-backed queries
already exist on the PG side (`*_tenant_idx` indexes). If a tenant
grows large, the store protocol is the seam where pagination lands —
documented, not yet needed.

## Observability

- `GET /healthz` — liveness.
- `GET /v1/audit` — integrity signal (`verified`, `chain_length`,
  `head`); a monitoring hook can alert on `verified: false`.
- Structured request errors via `ApiError` → JSON `{error}` with
  correct status codes; server logs unhandled 500s.

## Explicit non-goals (pilot)

- No user accounts / SSO / RBAC beyond key scope (see ADR-011).
- No queues, workers, or caches — nothing asynchronous exists yet.
- No multi-region; single deployment secret, single Postgres.
- No pagination on list endpoints (pilot volume).
