# Pilot Runbook — running a work-sample screen with redline

For recruiters and hiring teams. No engineering required beyond the
one-time install (`docs/INSTALL.md`). Everything here happens in the
web app.

## The shape of a screen

1. You pick a **flawed proposal** — a polished domain memo with 1–2
   serious, planted problems (a stale number, a broken assumption, a
   compliance miss).
2. The candidate gets a timed link, reads it, and edits it like real
   work: comments, rewrites, and (optionally) AI assistance — all
   captured.
3. The engine scores what they **questioned**, what they **fixed**,
   and how they **directed AI** — the judgment signals a résumé can't
   show.
4. You read the report, record the outcome, and the audit chain
   attests every step.

## Day 0 — setup (10 minutes)

1. **Sign in** at `/login`. First time only: use the shared passphrase
   from `.env` (`REDLINE_DASHBOARD_TOKEN`).
2. On `/pipeline` → **team** → **+ recruiter**: create an account per
   person (username, display name, password ≥10 chars). Everyone signs
   in with their own account after this — the audit trail carries
   names, not "anonymous".
3. **Add the role**: **+ role** — the title + domain you're hiring for
   (e.g. "Ops Analyst", `ops`).
4. **Add the candidate**: **+ candidate** — display name + your ATS
   reference or email. PII lives in `external_ref`, not the workflow.

## Each candidate — assign (1 minute)

On `/pipeline` → **assign**:

1. Pick the **candidate**, the **role**, and a **flawed proposal** from
   the library (the picker shows title, domain, version, flaw count).
2. Set **due** as an ISO-8601 deadline (e.g. `2026-02-01T17:00:00Z`) —
   the engine enforces it on server wall-clock; late submits get a
   friendly closed state.
3. **Assign** → **Mint invite link** → copy the `/a/rlc_…` link and
   send it to the candidate. It's shown once; only its hash persists.

Candidate experience: open link → read proposal → mark it up
(comment, replace, delete) → submit. No account needed — the link is
the credential.

## Reading the report

When they submit, the pipeline row shows the rubric:

| Dimension | What it measures |
|---|---|
| `questioned` | Did they flag the planted flaws (comments near the anchor)? |
| `fixed` | Did they correct them toward the ground truth? |
| `directed_ai` | Did they use AI as a tool (prompt/paste telemetry) rather than paste through? |

**Report** expands the full `ScoreReport` JSON. The red flags to read
for:

- **Formatting-only passes** — cosmetic edits, no flaws touched. The
  "silent polish" failure mode this product exists to catch.
- **AI paste with no edits** — used the AI output without applying
  judgment. `directed_ai` separates this from real direction.

**Proof-of-work link** mints a public `/proof/{token}` page — a
redacted, verifiable artifact you can attach to the ATS record.

## After the decision

- Mark **hired** / **rejected** on the row — feeds
  `GET /v1/calibration` so you can later check whether scores aligned
  with outcomes.
- **revoke** an invite link any time before submission if the loop
  needs to close early.
- **Audit**: `GET /v1/audit` (any tenant key) returns the hash-chained
  event trail — every assign, mint, submit, score, and outcome,
  attributed to the signed-in recruiter.

## House rules for a fair pilot

- **Don't preview the flaws to candidates** — the whole point is
  whether they find them.
- Give a real deadline (24–72h works well).
- Use one proposal per role so scores compare across candidates.
- Library items are synthetic sample assessments — fine for screening,
  but say so if a candidate asks what the memo is.

## Ops reference

| Task | Where |
|---|---|
| Sign in / sign out | `/login`, or the pipeline header |
| Manage recruiters | `/pipeline` → **team** |
| Assign | `/pipeline` → **assign** |
| Revoke invite | assessment row → `revoke` |
| Outcome | report row → `hired` / `rejected` |
| API detail | `docs/API_REFERENCE.md` |
| Incidents / runbooks | `docs/OPERATIONS.md` |
