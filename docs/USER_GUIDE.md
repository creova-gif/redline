# redline — user guide

The manual for the installed product. Install first (`docs/INSTALL.md`),
then this is how to use it day to day.

## What redline is

A work-sample hiring engine. Instead of asking candidates to whiteboard,
you hand them a deliberately flawed proposal and watch them edit it —
the same way they'd review a document on the job. Their edit trail is
captured, scored against a rubric, and sealed in a hash-chained audit
log you can verify independently.

## The loop at a glance

```
 create assessment → mint invite → candidate edits → submit →
 score → record outcome → calibration → share a proof page
```

## Employer flow

### 1. Sign in

`/login` → your recruiter username + password, or the shared dashboard
passphrase from `.env` (`REDLINE_DASHBOARD_TOKEN`) as a fallback.
Recruiter accounts are 12h sessions; every action lands in the audit
chain under your name (`apikey:{id}/recruiter:{username}`).

**First run:** sign in with the passphrase, then on `/pipeline` →
**team** → **+ recruiter** create your accounts (username, display
name, password ≥10 chars). After that each person signs in with their
own account — the audit trail stops being anonymous. Disable an
account from the same section; its sessions die immediately.

### 2. Set up your org

Roles and candidates are yours — add them once, reuse them across
assessments. On `/pipeline` use **+ role** (title + domain) and
**+ candidate** (name + your ATS reference). A fresh install ships
with a seeded proposal library (synthetic benchmark pack) so the
assign flow works out of the box.

### 3. Create an assessment

`/pipeline` → pick a candidate + role + flawed proposal + deadline →
**Assign**. The pipeline table shows every assessment with its status.

### 4. Invite candidates

On the assessment row → **Invite** → enter name + email → **Mint
invite**. You get a one-time link (`/a/<token>`) — send it to the
candidate by email or your ATS. Links expire with the deadline you set.

- **Revoke** kills a link before it's used.
- Each invite is a distinct token — leaks are attributable.

### 5. Watch the pipeline

`/pipeline` lists every invite with its state: sent, opened, in
progress, submitted, or expired. Deadlines are enforced server-side —
a late submit is rejected, not fudged.

### 6. Review a submission

Open a submitted response → **Score**. The rubric panel walks each
dimension (what they fixed, what they missed, how they reasoned) and the
engine maps it to a calibrated band: **STRONG / REVIEW / WEAK**. The
verdict lands in the pipeline.

### 7. Record the outcome

Did you advance them? Mark the real-world outcome — redline's
calibration surface aggregates outcomes so you can see whether the
bands predict hires (that's the moat, and it only works if outcomes
are recorded honestly).

### 8. Share proof

**Proof page** — a shareable, tamper-evident record of the assessment
run: what the candidate was given, what they did, when, and the verdict.
Send the link to a hiring manager or your legal/compliance team; they
can verify the hash chain without an account.

## Candidate flow

No account, no install — everything happens at the invite link.

1. Open the `/a/<token>` link.
2. Read the flawed proposal (it has seeded errors — some obvious, some
   subtle).
3. Edit it in place. The editor captures the full revision trail.
4. Submit before the deadline. Expired links stop accepting edits.

## Verify an audit trail (anyone)

Every assessment is hash-chained. To verify without trusting the server:

```bash
# docker mode:
docker compose run --rm cli -m srv.audit_verify --assessment <id>
# native:
./.venv/bin/python -m srv.audit_verify --assessment <id>
```

A green result means the stored event log hasn't been modified since
the run. This is the integrity claim the product makes to compliance
teams — use it.

## Housekeeping

| Task | How |
|---|---|
| Read product feedback | `/feedback` (public intake) or `GET /v1/feedback` |
| Revoke an invite | pipeline row → **Revoke** |
| Rotate secrets | see `docs/INSTALL.md` → "Rotate" |
| Check health | `curl localhost:8321/healthz` or `./bin/redline status` |

## FAQ

**Can candidates cheat by sharing the link?** The link is a bearer
token — treat it like a test paper. Revoke + remint if one leaks; each
invite has its own id so a leaked token is traceable.

**What happens when the deadline passes?** The server rejects further
submits for that invite. The pipeline shows `expired`.

**Where does the data live?** In your Postgres — you own it. Export
paths are portable by design (`docs/DATABASE_DESIGN.md`).

**Is there a per-recruiter login?** Yes — **team** on `/pipeline`
manages accounts (add/disable). The shared passphrase stays as an ops
fallback; writes made under it audit as the generic `web:employer`
actor, so prefer named accounts.

**How do I report a problem?** `/feedback` in the app, or a GitHub
issue (templates under `.github/ISSUE_TEMPLATE/`).
