#!/usr/bin/env bash
# redline installer — clone → configured secrets → provisioned keys → running stack.
#
#   ./install.sh            auto-detect: Docker install if available, else native
#   ./install.sh --docker   force the container path
#   ./install.sh --native   force the native (python + node) path
#
# What it does:
#   1. writes .env with generated secrets (never commits; see .env.example)
#   2. provisions a tenant API key against Postgres (key shown once, hashed at rest)
#   3. mints a self-hosted license token (enterprise tier, 2-year validity)
#   4. starts the app and waits for health
#
# Re-running is safe: existing .env values and keys are kept.
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:---auto}"
mkdir -p .redline

say()  { printf '\n\033[1m==>\033[0m %s\n' "$*"; }
info() { printf '    %s\n' "$*"; }
die()  { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

gen_secret() {
  openssl rand -hex 24 2>/dev/null \
    || python3 -c 'import secrets; print(secrets.token_hex(24))'
}

env_get() { grep "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2-; }

upsert_env() { # KEY VALUE
  if grep -q "^$1=" .env; then
    sed -i.bak "s|^$1=.*|$1=$2|" .env && rm -f .env.bak
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}

ensure_env() {
  if [ ! -f .env ]; then
    cp .env.example .env
    say "created .env with generated secrets"
  fi
  local k v
  for k in REDLINE_API_SECRET REDLINE_DASHBOARD_TOKEN POSTGRES_PASSWORD; do
    v="$(env_get "$k")"
    if [ -z "$v" ] || [ "$v" = "dev-secret" ]; then
      upsert_env "$k" "$(gen_secret)"
      info "generated $k"
    fi
  done
  if [ -z "$(env_get REDLINE_TENANT)" ]; then
    upsert_env REDLINE_TENANT "main"
  fi
  if [ -z "$(env_get REDLINE_SITE_URL)" ]; then
    upsert_env REDLINE_SITE_URL "http://localhost:3000"
  fi
}

extract_key() { awk '/^key: rlk_/{print $2}'; }

license_dates() { # prints "issued expires"
  python3 - <<'PY'
from datetime import UTC, datetime, timedelta
now = datetime.now(UTC)
print(now.replace(microsecond=0).isoformat(),
      (now + timedelta(days=730)).replace(microsecond=0).isoformat())
PY
}

wait_http() { # URL NAME — poll up to ~60s
  for _ in $(seq 1 60); do
    if curl -fs "$1" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  die "$2 did not become healthy at $1 — check logs"
}

# ---------------------------------------------------------------- docker

install_docker() {
  command -v docker >/dev/null || die "docker not found"
  docker compose version >/dev/null 2>&1 || die "docker compose v2 required"
  ensure_env

  say "building images (first run takes a few minutes)"
  docker compose --profile tools build
  docker compose up -d db

  # POSTGRES_PASSWORD only takes effect when the pg volume is first
  # initialized — reconcile it so an existing volume always matches .env.
  say "reconciling database credentials"
  for _ in $(seq 1 30); do
    docker compose exec -T db pg_isready -q -U redline 2>/dev/null && break
    sleep 1
  done
  docker compose exec -T db psql -U redline -d redline -q \
    -c "ALTER USER redline WITH PASSWORD '$(env_get POSTGRES_PASSWORD)'" \
    || die "could not set the database password to match .env"

  if [ -z "$(env_get REDLINE_API_KEY)" ]; then
    say "provisioning tenant API key"
    out="$(docker compose run --rm cli -m srv.provision --init-db \
      --tenant "$(env_get REDLINE_TENANT)" --label "self-hosted install" 2>&1)" \
      || die "provisioning failed: $out"
    key="$(printf '%s\n' "$out" | extract_key)"
    [ -n "$key" ] || die "could not read key from provisioner output: $out"
    upsert_env REDLINE_API_KEY "$key"
    info "tenant key minted and stored in .env (only its hash is in the DB)"
  else
    info "REDLINE_API_KEY already set — skipping provisioning"
  fi

  if [ -z "$(env_get REDLINE_DEMO_LICENSE)" ]; then
    say "minting self-hosted license"
    read -r issued expires <<< "$(license_dates)"
    if ! lic="$(docker compose run --rm cli -m srv.mint_license \
      --licensee "$(env_get REDLINE_TENANT)" --tier enterprise \
      --issued-at "$issued" --expires-at "$expires")"; then
      die "license minting failed"
    fi
    lic="$(printf '%s\n' "$lic" | tail -1)"
    [ -n "$lic" ] || die "empty license token from minter"
    upsert_env REDLINE_DEMO_LICENSE "$lic"
  fi

  say "seeding the proposal library"
  docker compose run --rm cli -m srv.seed_library     || die "library seeding failed"

  docker compose up -d
  wait_http "http://localhost:8321/healthz" "api"
  wait_http "http://localhost:3000" "web"
  echo docker > .redline/mode

  say "redline is installed and running"
  cat <<EOF

    app          http://localhost:3000
    api          http://localhost:8321
    health       http://localhost:8321/healthz

    manage       ./bin/redline status | logs | stop | start
    docs         docs/INSTALL.md, docs/USER_GUIDE.md

    secrets      .env (keep it private — it holds your API key,
                 signing secret and dashboard passphrase)
EOF
}

# ---------------------------------------------------------------- native

install_native() {
  command -v python3 >/dev/null || die "python3 >= 3.11 required"
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)' \
    || die "python >= 3.11 required"
  command -v node >/dev/null || die "node >= 20 required"
  node -e 'process.exit(process.version.slice(1).split(".")[0] >= 20 ? 0 : 1)' \
    || die "node >= 20 required"
  command -v npm >/dev/null || die "npm required"
  ensure_env

  local dsn
  dsn="$(env_get REDLINE_DSN)"
  [ -n "$dsn" ] || die "set REDLINE_DSN in .env to your Postgres database
       (e.g. postgresql://redline:secret@localhost:5432/redline),
       or run ./install.sh --docker to use the bundled Postgres"

  say "installing the engine (python venv at .venv)"
  python3 -m venv .venv
  ./.venv/bin/pip install --quiet --upgrade pip
  ./.venv/bin/pip install --quiet -e .

  say "building the web app"
  (cd web && npm ci --silent && npm run build)

  if [ -z "$(env_get REDLINE_API_KEY)" ]; then
    say "provisioning tenant API key"
    out="$(./.venv/bin/python -m srv.provision --init-db --dsn "$dsn" \
      --tenant "$(env_get REDLINE_TENANT)" --label "self-hosted install" 2>&1)" \
      || die "provisioning failed: $out"
    key="$(printf '%s\n' "$out" | extract_key)"
    [ -n "$key" ] || die "could not read key from provisioner output: $out"
    upsert_env REDLINE_API_KEY "$key"
  fi

  if [ -z "$(env_get REDLINE_DEMO_LICENSE)" ]; then
    say "minting self-hosted license"
    read -r issued expires <<< "$(license_dates)"
    if ! lic="$(./.venv/bin/python -m srv.mint_license \
      --licensee "$(env_get REDLINE_TENANT)" --tier enterprise \
      --issued-at "$issued" --expires-at "$expires" \
      --secret "$(env_get REDLINE_API_SECRET)")"; then
      die "license minting failed"
    fi
    lic="$(printf '%s\n' "$lic" | tail -1)"
    [ -n "$lic" ] || die "empty license token from minter"
    upsert_env REDLINE_DEMO_LICENSE "$lic"
  fi

  say "seeding the proposal library"
  ./.venv/bin/python -m srv.seed_library --dsn "$dsn"     || die "library seeding failed"

  echo native > .redline/mode
  say "redline is installed (native mode)"
  cat <<'EOF'

    start everything:   ./bin/redline start
    then open:          http://localhost:3000

    manage              ./bin/redline status | logs | stop
    docs                docs/INSTALL.md, docs/USER_GUIDE.md
EOF
}

# ---------------------------------------------------------------- entry

case "$MODE" in
  --docker) install_docker ;;
  --native) install_native ;;
  --auto)
    if command -v docker >/dev/null && docker compose version >/dev/null 2>&1; then
      install_docker
    else
      install_native
    fi
    ;;
  *) die "usage: ./install.sh [--docker|--native]" ;;
esac
