# Deployment Guide

## Architecture

```
            Internet
               │  (TLS reverse proxy: Caddy / nginx / ALB — NOT included)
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
and migrate publish no ports.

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

### Monitoring

- Prometheus: `http://127.0.0.1:9090` → Status → Targets (`llm-eval-api`, `llm-eval-worker`).
- Grafana: `http://127.0.0.1:3001` (user `GRAFANA_USER`/default `admin`, password
  `GRAFANA_PASSWORD`); the Prometheus datasource and the "LLM Eval" dashboard are provisioned.
- Reach them remotely with an SSH tunnel (`ssh -L 3001:127.0.0.1:3001 host`) or a
  authenticated reverse proxy. Do not publish them with `0.0.0.0`.
- `/metrics` on the API is unauthenticated; block it at your reverse proxy for external traffic.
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

```bash
# Backup (custom format, compressed)
docker compose -f docker-compose.prod.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backup-$(date +%F).dump
# Restore into a running stack
docker compose -f docker-compose.prod.yml exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backup-YYYY-MM-DD.dump
```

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

- No TLS termination, WAF or public cloud config is included — put a reverse proxy in front.
- The dashboard is read-mostly; it has no UI for creating projects/keys or submitting evaluations.
- `GET /api/v1/datasets` is a stub (HTTP 501).
- Next.js 14.2.35 is the latest 14.x; `npm audit` still lists advisories fixed only in
  Next 15/16 (mostly image optimizer / specific features the dashboard does not use).
  Upgrading the major version is a follow-up.
- Prometheus multiprocess mode is not configured (see Monitoring).
