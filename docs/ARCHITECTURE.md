# Architecture — `redline`

How the system is put together. Decision-level context lives in the
ADRs (`docs/adr/002`–`013`); this is the map.

## Shape

A **two-service deployment**: a Python engine/API and a Next.js web
tier that proxies it.

```
┌──────────┐   ┌───────────────────────┐   ┌──────────────────────┐
│ candidate │   │ employer / recruiter  │   │ partner (audit,      │
│ (invite    │   │ (pipeline UI)       │   │  share readers)      │
│  link)     │   │                     │   │                      │
└────┬──────┘   └─────────┬───────────┘   └──────────┬───────────┘
     │ /a/rlc_…           │ /pipeline                │ /v1/share/*,
     │                    │ (dashboard cookie)       │ /v1/audit
     ▼                    ▼                          │
┌─────────────────────────────────────────┐          │
│ web/ — Next.js App Router               │          │
│   marketing pages (paper register)      │          │
│   app surfaces  (night register)        │          │
│   /api/* proxies inject tenant key      │          │
└────────────────┬────────────────────────┘          │
                 │ X-Api-Key (server-held)           │ bearer / token
                 ▼                                   ▼
┌───────────────────────────────────────────────────────────┐
│ srv/ — Python engine + HTTP API (BaseHTTPRequestHandler)  │
│   api.py        route table, auth dispatch, error mapping │
│   _App          business ops: assign, submit, score,      │
│                 invite, share, outcomes, feedback, audit  │
│   engine        deterministic event-sourced core          │
│   store.py      Store protocol (memory impl)              │
│   pgstore.py    Postgres impl, parity-tested              │
│   auth.py       key + token minting, hash-only secrets    │
│   candidate.py  invite tokens (rlc_), redacted docs       │
│   share.py      proof-of-work share tokens                │
│   ee/license.py feature-gated license tokens              │
└───────────────┬───────────────────────────────────────────┘
                │
        ┌───────▼────────┐
        │ Postgres        │  db/schema.sql — 17 tables
        │ (or MemoryStore │
        │  for dev)       │
        └─────────────────┘
```

## Boundaries and why they sit there

- **Engine is deterministic and event-sourced.** All state transitions
  are events; `submitted_at`-style fields are *caller-declared claims*
  the audit chain attests, not trusted clock. Replay is byte-exact —
  that is what makes `GET /v1/audit` verification meaningful
  (ADR-003, ADR-009).
- **Wall-clock policy lives only at ingest.** Invite `due_at`
  enforcement happens in `candidate_submit` at request time on server
  time; replayed events never re-run policy (ADR-012 consequences).
- **Web tier holds credentials; browsers hold none.** Proxies inject
  `REDLINE_API_KEY` server-side. The candidate path needs none — the
  `rlc_` invite token is itself the credential (ADR-012).
- **Redaction by construction.** The candidate-facing doc type has no
  flaw/tenant fields, so the API cannot leak them — the type is the
  boundary (ADR-002).
- **Hash-only secrets at rest.** API keys, invite tokens, share tokens
  are stored as digests; plaintext is shown once at mint (ADR-011/012).
- **Feature gating is license-based.** `PROOF_OF_WORK_PAGES` and
  `ATS_CALIBRATION` require an `X-License` token signed by
  `REDLINE_API_SECRET` — the closed-core boundary (ADR-005).

## Tenancy

Single-chain audit log across tenants (one sequence — seq gaps prove
other tenants' writes without leaking detail). Every scoped table
carries `tenant_id`; every scoped route filters on the key-bound
tenant. Platform keys administer but cannot read tenant data
(verified in `test_auth_api.py`).

## Failure posture

- Engine restart on Postgres: hydrate state from tables + replay the
  audit tail (ADR-009); tested in `test_hydrate.py`.
- Engine down while web is up: proxies return 502; candidate pages
  render a friendly failure, never a stack.
- Corrupt/tampered audit chain: `GET /v1/audit` returns
  `verified: false`; external parties can re-walk digests themselves.
