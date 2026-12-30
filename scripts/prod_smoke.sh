#!/usr/bin/env bash
# prod_smoke.sh — post-deploy verification loop for a live redline install.
#
# Exercises the real product path, in order:
#   api /healthz → create role → create candidate → assign → mint invite →
#   open invite resolves (api) → candidate page renders (web)
#
# Usage:
#   API=https://api.example.com WEB=https://app.example.com \
#   REDLINE_API_KEY=rlk_... ./scripts/prod_smoke.sh
#
# Writes real rows (role/candidate/assessment/invite) — revoke the invite
# after via DELETE /v1/assessments/{aid}/invite/{tid} if they should not
# persist. Exit non-zero on the first failing step.
set -euo pipefail

API="${API:?set API (e.g. https://api.example.com)}"
WEB="${WEB:?set WEB (e.g. https://app.example.com)}"
KEY="${REDLINE_API_KEY:?set REDLINE_API_KEY (tenant rlk_ key)}"

J() { python3 -c "import json,sys; print(json.load(sys.stdin)$1)"; }
step() { printf 'smoke: %-34s' "$1"; }
ok()   { printf 'ok\n'; }

step "api /healthz"
curl -sf -m 60 "$API/healthz" | J "['ok']" >/dev/null && ok

step "POST /v1/roles"
ROLE=$(curl -sf -m 60 -X POST "$API/v1/roles" -H "X-Api-Key: $KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"title\":\"Smoke Role $(date +%s)\",\"domain\":\"ops\"}")
RID=$(echo "$ROLE" | J "['id']") && ok

step "POST /v1/candidates"
CAND=$(curl -sf -m 60 -X POST "$API/v1/candidates" -H "X-Api-Key: $KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"display_name\":\"Smoke Candidate\",\"external_ref\":\"smoke-$(date +%s)\"}")
CID=$(echo "$CAND" | J "['id']") && ok

step "GET /v1/proposals"
PROP=$(curl -sf -m 60 "$API/v1/proposals" -H "X-Api-Key: $KEY" | J "['proposals'][0]['id']") && ok

step "POST /v1/assessments"
NOW=$(date -u +%Y-%m-%dT%H:%M:%S+00:00)
DUE=$(date -u -v+7d +%Y-%m-%dT%H:%M:%S+00:00 2>/dev/null || date -u -d '+7 days' +%Y-%m-%dT%H:%M:%S+00:00)
ASSESS=$(curl -sf -m 60 -X POST "$API/v1/assessments" -H "X-Api-Key: $KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"proposal_id\":\"$PROP\",\"candidate_id\":\"$CID\",\"role_id\":\"$RID\",\"assigned_at\":\"$NOW\",\"due_at\":\"$DUE\"}")
AID=$(echo "$ASSESS" | J "['id']") && ok

step "POST /v1/assessments/{id}/invite"
INV=$(curl -sf -m 60 -X POST "$API/v1/assessments/$AID/invite" -H "X-Api-Key: $KEY")
TOKEN=$(echo "$INV" | J "['token']") && ok

step "GET /v1/invite/{token} (open)"
curl -sf -m 60 "$API/v1/invite/$TOKEN" | J "['assessment_id']" >/dev/null && ok

step "web /a/{token} renders"
curl -sf -o /dev/null -m 90 "$WEB/a/$TOKEN" && ok

echo "smoke: all green — assessment $AID, invite ctok live"
