# Demo workflow — redline

A repeatable end-to-end walkthrough for customer demonstrations. Every
step runs against the real stack — no mock data.

## 0. Bring the stack up

```bash
# Postgres (schema + demo seed)
docker compose up -d db
python3 -m srv.run_pg --init-db \
  --dsn "postgresql://redline:redline@localhost:5433/redline" \
  --port 8321

# Mint a demo tenant key (printed once — save it)
python3 -m srv.provision mint --tenant demo-tenant --scope tenant \
  --dsn "postgresql://redline:redline@localhost:5433/redline"
# Or seed the documented DEV keys:
#   psql $DSN -f db/seed_demo.sql   → tenant key rlk_demo_tenant_key

# Web (marketing + app)
cd web
REDLINE_API_URL=http://localhost:8321 \
REDLINE_API_KEY=rlk_demo_tenant_key \
REDLINE_DEMO_LICENSE=<license from srv/mint_license.py> \
REDLINE_DASHBOARD_TOKEN=demo-pass \
npm run dev
# open /pipeline → redirects to /login → enter the passphrase
```

Dev shortcut (memory store, keys printed at boot — run unbuffered):
`python3 -u -m srv.api --bootstrap tenant:demo-tenant --bootstrap platform`

## 1. Marketing site (30 seconds)

- `/` — the mechanism: résumé struck through, edit emphasized.
- `/product` — the loop from assignment to sealed record.
- `/candidates` — what the candidate keeps (proof, attestation).
- `/security` — the guarantees a partner can re-check.
- `/pricing` — evaluate / pilot / enterprise.

## 2. Candidate experience (the hook)

- `/demo` — the marking editor on the bundled fixture: select text →
  comment / propose replace / propose delete; declare AI prompts and
  pastes (hashed live in the browser, never stored raw); "Finish &
  emit submission" shows the ops ledger.
- Narration: *"We don't score the document — we score what the
  candidate questioned, fixed, and directed AI to do."*

## 3. Employer loop (API or `/pipeline`)

```bash
KEY="X-Api-Key: rlk_demo_tenant_key"

# Pick a proposal from the shared library
curl -s -H "$KEY" http://localhost:8321/v1/proposals | head

# Assign it to a candidate (due_at is enforced on candidate submit)
curl -s -X POST -H "$KEY" -H 'content-type: application/json' \
  -d '{"proposal_id":"<id>","candidate_id":"cand-demo",
       "role_id":"role-eng","due_at":"2026-12-31T00:00:00Z"}' \
  http://localhost:8321/v1/assessments

# Mint the invite — the link is the whole credential
curl -s -X POST -H "$KEY" \
  http://localhost:8321/v1/assessments/<id>/invite
# → {"token":"rlc_…","path":"/a/rlc_…"}
```

Or click through `/pipeline`: assign → **mint invite link** → copy the
`/a/rlc_…` path.

## 4. Candidate marks + submit

Open `/a/rlc_…` in a second browser profile (no login — the token is
the credential). Mark the doc, submit → the sealed state shows the
**chain attestation** (`action`/`seq`/`digest`), never the score.

- Past `due_at` → `409 invite past due`.
- Revoked token → closed invite, read-only.

## 5. Score + proof + verify

- `/pipeline` → the row flips to `scored` with inline rubric scores.
- **report** expander → full `ScoreReport` (questioned / fixed /
  directed-AI, evidence-anchored, result-tag labeled).
- **proof-of-work link** → `/proof/<token>` — the candidate's public,
  redacted proof page.
- `GET /v1/audit` (tenant key) → recompute any event's digest
  client-side; the head digest is a notarizable anchor.

## 6. What to say about honesty

- Scores carry `synthetic | laboratory | pilot | production` tags —
  demo data is tagged, never oversold.
- Prompt telemetry persists as SHA-256 only — a table leak yields no
  credentials and no candidate text.
- `GET /v1/audit` is verifiable without trusting us.
