# Installing redline

redline is self-hosted software: you run it on your own machine or
server, like any app you download — one installer, then `redline start`.

## Requirements

Pick **one**:

| Path | You need |
|---|---|
| **Docker** (recommended) | Docker 24+ with Compose v2 (`docker compose version`). macOS, Windows, Linux. |
| **Native** | Python ≥ 3.11, Node ≥ 20, and a running Postgres ≥ 15 you can point a DSN at. |

## Install

```bash
git clone <this repo> redline
cd redline
./install.sh
```

The installer:

1. Creates `.env` and fills `REDLINE_API_SECRET`, `REDLINE_DASHBOARD_TOKEN`,
   and `POSTGRES_PASSWORD` with generated random values.
2. Builds the app (two containers, or a venv + Next.js build natively).
3. Provisions your tenant **API key** against Postgres — the plaintext
   lands in `.env` once; only its SHA-256 hash is stored.
4. Mints a self-hosted **license token** (enterprise tier, 2 years) into `.env`.
5. Starts everything and waits for `/healthz` + the web app.

Force a path: `./install.sh --docker` or `./install.sh --native`.
Re-running is safe — existing secrets and keys are kept.

> **Native path**: the installer cannot create a database for you — set
> `REDLINE_DSN` in `.env` first (e.g.
> `postgresql://redline:pass@localhost:5432/redline`).

## First login

- Open **http://localhost:3000** (or `$WEB_PORT` if you changed it)
- Employer dashboard: `/login` → your `REDLINE_DASHBOARD_TOKEN`
  passphrase (in `.env`), then create per-recruiter accounts on
  `/pipeline` → **team**. Or provision the first one directly:
  `python -m srv.provision --dsn "$REDLINE_DSN" --tenant main \
    --user ada --display-name "Ada" --password "…"`
- Candidates don't log in — you send them an invite link from a
  pipeline run (`/pipeline` → mint invite).

Everything else is in `docs/USER_GUIDE.md`; the pilot flow is in
`docs/PILOT_RUNBOOK.md`.

## Everyday commands

```bash
./bin/redline status     # what's running + health
./bin/redline logs       # follow logs (add a name: logs api / logs web)
./bin/redline stop       # stop the app
./bin/redline start      # start it again
./bin/redline update     # git pull + rebuild + restart
./bin/redline uninstall  # stop and remove (add --data to also wipe the DB)
```

## Where things live

| Thing | Location |
|---|---|
| Secrets / config | `.env` (never commit it) |
| Database | Docker volume `redline-pg` (Docker mode) or your Postgres (native) |
| Runtime state | `.redline/` — install mode, pid files, native logs |
| App code | this directory — `./bin/redline update` refreshes it |

## Changing configuration

Edit `.env`, then `./bin/redline restart`. See `.env.example` for every
variable. To expose beyond localhost (a team server), front the app with
a TLS reverse proxy, set `REDLINE_SITE_URL` to the public origin, and
re-publish the port mappings in `compose.yaml` — `docs/DEPLOYMENT.md`
has the full checklist.

## Rotate the dashboard passphrase or API key

```bash
# new passphrase: edit REDLINE_DASHBOARD_TOKEN in .env, then
./bin/redline restart

# mint an additional API key (keeps the old one working):
docker compose run --rm cli -m srv.provision --tenant main --label "rotated"

# revoke a key by id:
docker compose run --rm cli -m srv.provision --revoke key_<id>
```

## Uninstall

```bash
./bin/redline uninstall          # stops and removes containers/processes
./bin/redline uninstall --data   # additionally deletes the database volume
rm -rf redline                   # then remove the directory if you want
```

## Troubleshooting

- **`docker compose version` fails** — install Docker Desktop (mac/Win)
  or the compose plugin (Linux), or run `./install.sh --native`.
- **`did not become healthy`** — `./bin/redline logs api` shows the API
  error; nine times out of ten it's an unset/expired `REDLINE_DSN`.
- **`localhost:<port>` shows another app** — another dev server owns
  the port (check `lsof -iTCP:<port> -sTCP:LISTEN`). Set `WEB_PORT` in
  `.env` to a free port, update `REDLINE_SITE_URL` to match, then
  `./bin/redline restart`. macOS resolves `localhost` to IPv6 `::1`
  first, so a wildcard listener on another app will shadow a
  `127.0.0.1`-bound container — use a free port.
- **Forgot the dashboard passphrase** — it's `REDLINE_DASHBOARD_TOKEN`
  in `.env`.
- **Lost the API key** — provision a new one (command above); only the
  hash is stored so old plaintext is unrecoverable by design.
