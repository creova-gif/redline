# PR Review Log — `redline`

Register of reviewable bodies of work: status, reviewers, checks,
blockers, outcomes.

## Status: no remote

The repository has **no git remote configured** — there is nowhere to
open pull requests, no branch protection to respect, and no second
reviewer. Until a remote exists, work lands on local `main` as
coherent, tested commits; this log records that state and the
retroactive review evidence for each landing.

When a remote is provisioned: push `main`, and open PRs for future
slices per `.github/PULL_REQUEST_TEMPLATE.md`. The directive's
"agent may not approve its own PR" rule applies — approval requires a
reviewer who isn't the author.

## Commit register (self-reviewed; independent review pending remote)

| Commit | Scope | Checks at landing | Self-review notes |
|---|---|---|---|
| `ef31c32` | Feedback intake: `POST /v1/feedback` open, keyed `GET`, `/feedback` page | 162 tests, ruff/mypy/tsc, build | open route is intentionally anonymous-capable; tenant binding via valid key only; body capped 4000 |
| `447a79d` | Outcome UI + `GET /v1/outcomes` | 156 tests, tsc, build | list is tenant-scoped; proxy dashboard-gated |
| `41c4a59` | Employer auth gate | build, live 307→login→200, wrong-pass 401 | deny-by-default in prod; candidate paths stay open |
| `7ce5732` | Marketing site + records + ops docs | tests, build, visual captures 1440+390 | paper/night registers verified; kicker ban enforced |
| `baff2e1` | `/pipeline` employer UI + proposal/report reads | 152 tests, build | tenant injection on assign; proxies hold key |
| `57c0136` | Invite `due_at` enforcement | 148 tests | ingest-time wall-clock; replay determinism preserved; ADR-012 consequences updated |
| `f9918e7` | `GET /v1/audit` | 147 tests | tenant-scoped events; head notarization documented |
| `b37df3d` | `/a/[token]` candidate editor | 142 tests, build, live smoke | tenant injection on submit; redaction held |

## Blocking questions for a real reviewer (once remote exists)

1. `POST /v1/submissions` deliberately skips `due_at` — employer
   discretion or a hole? (ADR-012 records the intent.)
2. Dashboard gate is a shared passphrase — acceptable for pilot, or
   must real IAM land before any tenant's real data?
3. Open `POST /v1/feedback` is unauthenticated write — spam/abuse
   posture acceptable without edge rate limiting?
