# Deployment Guide

## Architecture

```
            Internet
               │  caddy (HTTPS, Let's Encrypt) — optional `--profile tls`
               ▼
   ┌────────────────────┐   server-side proxy adds X-API-Key
   │ dashboard (Next.js)│ ───────────────────────────────┐
   │  :3000, Basic auth │                                ▼
   └────────────────────┘                      ┌──────────────────┐
                                               │ api (FastAPI)    │──► postgres (volume)
   Prometheus ── scrapes api:8000/metrics ───► │  :8000           │──► redis (AOF volume)
   Prometheus ── scrapes worker:8000/metrics ► └──────────────────┘
        ▲                                      ┌──────────────────┐
        │                                      │ worker (arq)     │──► postgres / redis
   Grafana (provisioned)                       └──────────────────┘
   migrate (one-shot `alembic upgrade head`; api + worker wait for it)
```

Only the dashboard (and optionally the API) are meant to be reachable from outside, and
by default everything that is published binds to `127.0.0.1`. Postgres, Redis, the worker
and migrate publish no ports. With the `tls` profile, Caddy is the single public entry
point on ports 80/443. A `backup` service writes scheduled `pg_dump` files.

## Local development

```bash
cp .env.example .env
pip install -r requirements.txt && pip install -e ".[dev]"
docker compose up -d postgres redis      # dev compose, published on 127.0.0.1 only
alembic upgrade head
uvicorn app.main:app --reload            # API  :8000
arq app.worker.WorkerSettings            # worker
cd dashboard && cp .env.example .env.local && npm ci && npm run dev   # :3000
```

Or the whole dev stack: `docker compose up --build` (runs migrations inside the api
container — development only; dev credentials are hard-coded there and must never be
used in production).

## Production (Docker Compose)

### 1. Configure

```bash
cp .env.production.example .env          # .env is git-ignored
python -c "import secrets; print(secrets.token_urlsafe(32))"   # use for each secret
```

Required (compose refuses to render without them): `POSTGRES_PASSWORD`,
`ADMIN_API_TOKEN` (≥ 24 chars), `GRAFANA_PASSWORD`, `DASHBOARD_USER`,
`DASHBOARD_PASSWORD`. Set `CORS_ORIGINS` (JSON list, never `*`) to your public dashboard /
client origins. The API **and** worker refuse to start in `APP_ENV=production` if
`ADMIN_API_TOKEN` is short/missing, CORS contains `*`, the dev auth fallback is on, or the
database URL is a default/local value.

### 2. Validate, build, start

```bash
docker compose -f docker-compose.prod.yml config -q
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d --wait
```

Start order is enforced by compose: `postgres`/`redis` healthy → `migrate` exits 0 →
`api` and `worker` start → `dashboard` (after `api` healthy). If `migrate` fails, api and
worker never start: `docker compose -f docker-compose.prod.yml logs migrate`.

### 3. First-time bootstrap (API key for the dashboard)

Project and API-key management endpoints are protected by `X-Admin-Token`.

```bash
API=http://127.0.0.1:8000
PID=$(curl -sf -X POST $API/api/v1/projects -H "X-Admin-Token: $ADMIN_API_TOKEN" \
      -H 'Content-Type: application/json' -d '{"name":"my-project"}' | python -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -sf -X POST $API/api/v1/projects/$PID/api-keys -H "X-Admin-Token: $ADMIN_API_TOKEN" \
     -H 'Content-Type: application/json' -d '{"name":"dashboard","expires_in_days":365}'
# → the "key" field is shown ONCE. Put it in .env as EVAL_API_KEY=..., then:
docker compose -f docker-compose.prod.yml up -d dashboard
```

### 4. Smoke test the deployment

```bash
ADMIN_API_TOKEN=... DASHBOARD_URL=http://127.0.0.1:3000 DASHBOARD_USER=... DASHBOARD_PASSWORD=... \
PROMETHEUS_URL=http://127.0.0.1:9090 GRAFANA_URL=http://127.0.0.1:3001 GRAFANA_PASSWORD=... \
python scripts/smoke_test.py
```

It exercises health/readiness, auth rejection, project/key bootstrap, sync evaluation,
an async batch processed by the worker, quality gates (pass and fail), baseline +
regression detection, the dashboard proxy, Prometheus targets and Grafana provisioning.
The first evaluation downloads ML models (cached in the `hf_cache` volume), so allow a
few minutes (`JOB_TIMEOUT`, default 600 s).

### 5. HTTPS (public deployment)

Point DNS for two names at the server (e.g. `dashboard.example.com`, `api.example.com`),
open ports 80 and 443, then set in `.env`:

```bash
DASHBOARD_DOMAIN=dashboard.example.com
API_DOMAIN=api.example.com
ACME_EMAIL=you@example.com
```

```bash
docker compose -f docker-compose.prod.yml --profile tls up -d --wait
```

Caddy obtains and renews Let's Encrypt certificates automatically, redirects HTTP to
HTTPS, adds security headers (HSTS, nosniff, frame-deny) and returns 404 for `/metrics`
on the API domain. Keep `API_BIND`/`DASHBOARD_BIND` at `127.0.0.1`: Caddy reaches the
services over the internal network. Add `--profile tls` to every later `up`/`down`.

### Monitoring

- Prometheus: `http://127.0.0.1:9090` → Status → Targets (`llm-eval-api`, `llm-eval-worker`).
- Grafana: `http://127.0.0.1:3001` (user `GRAFANA_USER`/default `admin`, password
  `GRAFANA_PASSWORD`); the Prometheus datasource and the "LLM Eval" dashboard are provisioned.
- Reach them remotely with an SSH tunnel (`ssh -L 3001:127.0.0.1:3001 host`) or a
  authenticated reverse proxy. Do not publish them with `0.0.0.0`.
- `/metrics` on the API is unauthenticated; the bundled Caddy config blocks it publicly.
- Alert rules (`config/prometheus/alerts.yml`): API down, worker down, 5xx rate > 5%,
  p95 latency > 5 s, jobs failing permanently, rate limiter unable to reach Redis, LLM-judge
  failures. They show under Prometheus → Alerts. **No notifications are sent** until you add
  an Alertmanager (email/Slack/PagerDuty) and an `alerting:` block in `config/prometheus.yml`.
- Keep `API_WORKERS=1` unless you configure prometheus multiprocess mode — with several
  uvicorn workers each scrape sees only one process's counters.
- OpenTelemetry: set `OPENTELEMETRY_ENABLED=true` and `OPENTELEMETRY_ENDPOINT` (collector
  must exist; none is bundled). Requires the optional OTel packages.

### Migrations

`migrate` is the only place `alembic upgrade head` runs in production. To re-run after
an upgrade: `docker compose -f docker-compose.prod.yml up -d --build` (migrate runs
again, idempotently) or `docker compose -f docker-compose.prod.yml run --rm migrate`.
Rollback of one revision: `docker compose -f docker-compose.prod.yml run --rm migrate alembic downgrade -1`
(take a backup first).

### Backup and recovery

The `backup` service runs `pg_dump -Fc` every `BACKUP_INTERVAL_SECONDS` (default 24 h) into
the `db_backups` volume and deletes files older than `BACKUP_RETENTION_DAYS` (default 14).
Check it with `docker compose -f docker-compose.prod.yml logs backup` ("backup ok: ...").

**Copy backups off the server**: a dump on the same disk does not survive losing the disk.

```bash
# List / copy a dump to the host, then ship it elsewhere (S3, another machine, ...)
docker compose -f docker-compose.prod.yml exec backup ls -lh /backups
docker compose -f docker-compose.prod.yml cp backup:/backups/llm_eval-YYYYMMDDTHHMMSSZ.dump ./
# One-off manual backup
docker compose -f docker-compose.prod.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backup-$(date +%F).dump
# Restore into a running stack (stop api/worker first so nothing writes during the restore)
docker compose -f docker-compose.prod.yml stop api worker
docker compose -f docker-compose.prod.yml exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backup.dump
docker compose -f docker-compose.prod.yml start api worker
```

Test a restore periodically (e.g. into a scratch database with `createdb` + `pg_restore`).

All results live in PostgreSQL (`postgres_data` volume) — back it up and test restores.
Redis (`redis_data`, AOF) holds the arq queue and transient job state; if lost, in-flight
jobs must be resubmitted but no results are lost. Grafana state is in `grafana_data`
(dashboards are provisioned from the repo).

### Operations

- Rotate an API key: `POST /api/v1/projects/{id}/api-keys/{key_id}/rotate` (old key is
  disabled immediately), update `EVAL_API_KEY`, `up -d dashboard`.
- Worker retries: arq retries a failed job up to `WORKER_MAX_RETRIES`, jobs time out at 300 s;
  failed jobs store only the exception class name, not the message.
- Upgrade: `git pull && docker compose -f docker-compose.prod.yml up -d --build`.

### Troubleshooting

| Symptom | Check |
|---|---|
| `required variable X is missing` | Fill it in `.env` (see `.env.production.example`). |
| api/worker never start | `logs migrate` — they wait for a successful migration. |
| api exits: "Insecure production configuration" | The message lists which setting is unsafe. |
| Dashboard pages show 401 / empty | `EVAL_API_KEY` unset/invalid; browser prompts for `DASHBOARD_USER/PASSWORD`. |
| Jobs stay `queued` | `logs worker`; is it healthy? Redis reachable? First job downloads models (slow). |
| Prometheus target down | `docker compose ... ps`; worker health check hits `:8000/metrics`. |
| `/ready` returns 503 | Database unreachable from the API. |

## Known limitations

- No WAF, cloud-specific config or off-host backup shipping is included.
- Alert rules exist but no Alertmanager / notification channel is configured.
- The dashboard is read-mostly; it has no UI for creating projects/keys or submitting evaluations.
- `GET /api/v1/datasets` is a stub (HTTP 501).
- Prometheus multiprocess mode is not configured (see Monitoring).
