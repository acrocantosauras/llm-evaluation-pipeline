# LLM Evaluation Platform

A production-oriented LLM evaluation and quality-gate platform for RAG and LLM applications, with automated quality measurement, regression detection, CI/CD enforcement, and operational observability.

![Python](https://img.shields.io/badge/python-3.10+-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## Technology Stack

**Backend:** FastAPI, Python, Pydantic, SQLAlchemy, PostgreSQL, Alembic  
**Async Processing:** Redis, arq, Background Workers, Batch Processing, Retries, Idempotency  
**Evaluation:** Sentence Transformers, NLI, RAG Evaluation, LLM-as-a-Judge, Composite Scoring  
**Quality Engineering:** Quality Gates, Baselines, Regression Detection, Metric Thresholds  
**Security:** API Keys, SHA-256 Hashing, Project Isolation, Rate Limiting, CORS  
**Dashboard:** Next.js, React, TypeScript  
**Observability:** Prometheus, Grafana, OpenTelemetry, Structured Logging  
**Infrastructure:** Docker, Docker Compose, GitHub Actions, Automated Evaluation Gates

## What This Is

An end-to-end evaluation and quality-control platform for LLM and RAG applications. It measures answer quality, grounding, retrieval performance, latency, and cost, then uses quality gates and regression detection to prevent degraded AI systems from reaching production.

```text
                         User / CI
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
        Next.js Dashboard            FastAPI API
                                          │
                         ┌────────────────┼────────────────┐
                         ▼                ▼                ▼
                  Sync Evaluation    Redis + arq       PostgreSQL
                         │                │
                         │              Worker
                         │                │
                         └────────────┬───┘
                                      ▼
                              Evaluation Engine
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
              Quality Gates      Baselines         LLM Judge
                    │                 │
                    └────────────┬────┘
                                 ▼
                         Regression Detection
                                 │
                         Prometheus + Grafana
```

## Why This Project?

LLM applications can regress when prompts, models, retrieval systems, or application code change. Traditional unit tests cannot reliably detect these quality regressions.

This platform treats AI evaluation as an engineering control loop:

**Evaluate → Compare → Gate → Detect Regression → Decide whether to ship**

Instead of relying on manual inspection after every model, prompt, retrieval, or application change, the platform makes AI quality measurable and enforceable as part of the software delivery lifecycle.

## Features

### Evaluation Engine
- **Relevance Scoring** — Sentence-transformer embeddings
- **Hallucination Detection** — NLI-based factual consistency
- **Faithfulness** — Claim-level context support checking
- **Context Precision/Recall** — Retrieval quality measurement
- **Answer Relevancy** — Question-answer alignment scoring
- **Citation Correctness** — Source attribution verification
- **LLM-as-a-Judge** — Configurable provider, rubric-based semantic evaluation
- **Composite Scoring** — Weighted multi-metric scoring

### Platform
- **REST API** — 20+ endpoints with OpenAPI docs
- **Async Evaluation** — Background jobs via Redis + arq
- **Batch Evaluation** — Process multiple cases in one job
- **Quality Gates** — Configurable per-metric thresholds
- **Baselines** — Mark runs for comparison
- **Regression Detection** — Metric-aware direction (higher/lower is better)
- **API Authentication** — SHA-256 hashed API keys with project isolation
- **Rate Limiting** — Configurable per-project limits

### Observability
- **Prometheus Metrics** — API, evaluation, worker, judge metrics
- **OpenTelemetry Tracing** — Request tracing across services
- **Structured Logging** — JSON logs with correlation IDs
- **Grafana Dashboards** — Pre-configured monitoring

### CI/CD
- **Evaluation Quality Gates** — Run evaluations on every PR
- **Baseline Comparison** — Detect regressions automatically
- **GitHub Actions** — Full CI/CD workflow included

### Dashboard
- **Overview** — Stats, recent runs, health status
- **Run Details** — Metric scores, quality gate results
- **Jobs** — Async job status and progress
- **Quality Gates** — Threshold configuration
- **Baselines** — Baseline management
- **Evaluation Profiles** — Available evaluator sets

## What Makes This Different?

This project is not an LLM chatbot or a prompt wrapper.

It is an engineering platform for evaluating, comparing, and continuously validating LLM and RAG systems across their development lifecycle.

It combines:
- Multi-dimensional LLM/RAG evaluation
- Async and batch evaluation
- Configurable quality gates
- Baseline comparison
- Metric-aware regression detection
- LLM-as-a-judge evaluation
- CI/CD quality enforcement
- Project-scoped API authentication
- Rate limiting
- Operational observability
- Dashboard-based evaluation monitoring

The goal is to make AI quality **measurable, comparable, and enforceable** as part of the software delivery lifecycle.

## Quick Start

### Docker Compose (recommended)

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD in .env for production
docker compose up --build
```

Services: API (8000), Worker, PostgreSQL (5432), Redis (6379)

### Local Development

```bash
pip install -r requirements.txt
pip install -e ".[dev]"
cp .env.example .env
docker compose up -d postgres redis
alembic upgrade head
uvicorn app.main:app --reload
```

Worker in another terminal:

```bash
arq app.worker.WorkerSettings
```

### Dashboard

```bash
cd dashboard
npm install
npm run dev
```

Opens at:

```text
http://localhost:3000
```

## API Endpoints

### Health

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Application health check |
| `GET` | `/ready` | Database readiness check |
| `GET` | `/metrics` | Prometheus metrics endpoint |

### Authentication

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/projects` | Create a project |
| `GET` | `/api/v1/projects` | List projects |
| `POST` | `/api/v1/projects/{id}/api-keys` | Create a project API key |
| `DELETE` | `/api/v1/projects/{id}/api-keys/{key_id}` | Revoke an API key |

### Evaluations

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/evaluations` | Run a synchronous evaluation |
| `POST` | `/api/v1/evaluations/async` | Submit an asynchronous batch evaluation (202) |

### Runs & Jobs

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/runs` | List persisted evaluation runs |
| `GET` | `/api/v1/runs/{id}` | Retrieve evaluation run details |
| `GET` | `/api/v1/jobs` | List asynchronous evaluation jobs |
| `GET` | `/api/v1/jobs/{id}` | Retrieve job status and progress |
| `POST` | `/api/v1/jobs/{id}/cancel` | Cooperatively cancel a queued/running job |

### Quality & Baselines

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/quality-gates` | Create metric quality thresholds |
| `GET` | `/api/v1/quality-gates` | List configured quality gates |
| `POST` | `/api/v1/baselines` | Create a baseline from an evaluation run |
| `GET` | `/api/v1/baselines` | List project baselines |
| `GET` | `/api/v1/runs/{id}/compare/{baseline_id}` | Compare a run against a baseline |

### Configuration

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/profiles` | List available evaluation profiles |

Interactive API documentation is available at:

```text
http://localhost:8000/docs
```

### Authentication

Protected API endpoints require a project API key. Send the key using either the `X-API-Key` header or an `Authorization: Bearer <key>` header.

For local development, create a project and API key using the authentication endpoints before submitting protected evaluations.

```bash
curl -X POST http://localhost:8000/api/v1/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "local-development"}'
```

## Example: Submit Evaluation

A synchronous evaluation accepts an LLM response and its supporting context and returns structured evaluation results.

```bash
curl -X POST http://localhost:8000/api/v1/evaluations \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-api-key>" \
  -d '{
    "conversation": {
      "model_response": "Ibuprofen can cause stomach upset and drowsiness.",
      "input_tokens": 20,
      "output_tokens": 10
    },
    "context": [
      {"text": "Ibuprofen may cause stomach upset as a common side effect."}
    ]
  }'
```
The evaluation engine runs the configured evaluators and returns structured metric results that can be persisted, compared against quality gates, or used as a baseline for future regression detection.

## Example: Batch Evaluation

Asynchronous evaluation supports multiple evaluation cases in a single job. The API returns a job ID immediately, while the Redis/arq worker processes the batch in the background.

```bash
curl -X POST http://localhost:8000/api/v1/evaluations/async \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-api-key>" \
  -d '{
    "items": [
      {
        "conversation": {
          "model_response": "Drug X reduces fever."
        },
        "context": [
          {"text": "Drug X is used to reduce fever."}
        ]
      },
      {
        "conversation": {
          "model_response": "Drug Y may cause drowsiness."
        },
        "context": [
          {"text": "Drug Y may cause drowsiness."}
        ]
      }
    ]
  }'
```
The returned job can then be monitored through the jobs API until processing completes. Completed evaluation runs can be used for quality-gate checks, baseline creation, and regression comparison.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | Application environment |
| `DATABASE_URL` | `postgresql+psycopg://...` | PostgreSQL URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL |
| `WORKER_CONCURRENCY` | `2` | Max concurrent worker jobs |
| `WORKER_MAX_RETRIES` | `3` | Max retry attempts |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed origins |
| `RATE_LIMIT_REQUESTS` | `100` | Requests per window |
| `RATE_LIMIT_WINDOW` | `60` | Rate limit window (seconds) |
| `RATE_LIMIT_FAIL_CLOSED` | `false` | If `true`, return 503 when the Redis-backed limiter is unreachable; default fails **open** (documented tradeoff) |
| `MAX_BATCH_ITEMS` | `100` | Max items per async batch submission |
| `EVAL_MAX_CONCURRENCY` | `4` | Max concurrent blocking evaluations per API process |
| `EVAL_SLOT_TIMEOUT` | `30` | Seconds to wait for an evaluation slot before returning 503 |
| `ALLOW_DEV_AUTH_FALLBACK` | `false` | Explicit opt-in for the dev-only unauthenticated fallback. Never honored when `APP_ENV=production\|ci` |
| `PROMETHEUS_ENABLED` | `true` | Enable metrics endpoint |
| `OPENTELEMETRY_ENABLED` | `false` | Enable tracing |

## Running Tests

```bash
pytest -q
ruff check .
ruff format --check .
```

### Current Validation

```text
215 tests passing
Ruff checks passing
Docker Compose configuration validated
Production Docker Compose configuration validated
```

The test suite covers:

- API behavior
- synchronous evaluation
- asynchronous evaluation
- Redis queue behavior
- worker lifecycle
- quality gates
- baseline comparison
- regression detection
- authentication
- API key lifecycle
- project isolation
- rate limiting
- observability
- OpenAPI schema
- evaluator behavior

## Project Structure

```text
app/
├── main.py                  # FastAPI application
├── worker.py                # arq background worker
├── core/
│   ├── config.py            # Environment-based settings
│   ├── enums.py             # Status enums
│   └── security.py          # API key management
├── api/
│   ├── deps.py              # Auth, rate limiting, request ID
│   ├── routes/              # 20+ endpoint handlers
│   └── schemas/             # Pydantic models
├── services/                # Business logic layer
├── observability/           # Prometheus, OTel, structured logging
└── db/                      # SQLAlchemy models + session

evaluator/
├── base.py                  # MetricResult, BaseEvaluator
├── registry.py              # Evaluator registry + profiles
├── composite.py             # Weighted composite scoring
├── judge.py                 # LLM-as-a-judge
├── profiles.py              # Evaluation profiles
├── faithfulness.py          # Claim-level support checking
├── context_precision.py     # Retrieval precision
├── context_recall.py        # Retrieval recall
├── answer_relevancy.py      # QA alignment
├── citation_correctness.py  # Source attribution
├── relevance.py             # Embedding similarity
├── hallucination.py         # NLI detection
├── latency.py               # Execution timing
└── cost.py                  # Token cost estimation

dashboard/                   # React/Next.js dashboard
alembic/                     # Database migrations (5)
tests/                       # 215 tests
.github/workflows/           # CI evaluation quality gate
config/                      # Prometheus + Grafana config
├── prometheus.yml
└── grafana/                 # Auto-provisioned dashboards
scripts/
└── evaluate_ci.py           # CI quality gate script
examples/
└── ci_evaluation_dataset.json
```

## Evaluation Profiles

The platform supports predefined evaluation profiles that bundle evaluators for different use cases.

| Profile | Purpose |
|---------|---------|
| `basic` | Core answer-quality and traditional metric evaluation |
| `rag` | RAG evaluation covering grounding and retrieval quality |
| `rag_strict` | Stricter RAG evaluation with additional quality checks |
| `judge` | Rubric-based LLM-as-a-judge evaluation |

Profiles allow users to select an appropriate evaluation strategy without manually configuring individual evaluators, making the same evaluation framework reusable across different LLM and RAG testing workflows.

## CI/CD Quality Gate

The repository includes a GitHub Actions workflow that:

1. Runs the full automated test suite
2. Starts isolated PostgreSQL and Redis service containers
3. Applies the latest Alembic database migrations
4. Runs representative LLM evaluation cases from the CI dataset
5. Collects evaluator metrics for each case
6. Compares results against configured quality-gate thresholds
7. Reports individual metric PASS/FAIL results
8. Fails the CI job when the configured quality gate is not satisfied

```yaml
# .github/workflows/ci-evaluation.yml
# Runs evaluation quality checks in CI
```

The workflow turns AI-quality regressions into an automated CI signal by evaluating representative samples against configurable thresholds and failing the build when quality gates are not satisfied.

## Production Deployment

The full production stack (Postgres, Redis, one-shot migrations, API, arq worker, Next.js
dashboard, Prometheus, Grafana) is defined in `docker-compose.prod.yml`. See
**[docs/deployment.md](docs/deployment.md)** for architecture, required environment
variables, bootstrap, monitoring, backup/recovery and troubleshooting.

```bash
cp .env.production.example .env      # fill in the REQUIRED secrets
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d --wait
python scripts/smoke_test.py         # see docs/deployment.md for its env vars
```

Key points:

- `migrate` runs `alembic upgrade head` once; `api` and `worker` start only after it exits 0.
- Required secrets: `POSTGRES_PASSWORD`, `ADMIN_API_TOKEN`, `GRAFANA_PASSWORD`, `DASHBOARD_USER`, `DASHBOARD_PASSWORD`.
- Project / API-key management endpoints require the `X-Admin-Token` header (`ADMIN_API_TOKEN`); they are disabled if it is not set in production.
- Postgres/Redis/worker publish no ports; API, dashboard, Prometheus and Grafana bind to `127.0.0.1` by default.
- The API and worker refuse to start with an insecure production configuration.
- HTTPS: `--profile tls` adds a Caddy reverse proxy with automatic Let's Encrypt certificates.
- A `backup` service takes scheduled `pg_dump` backups; Prometheus ships with alert rules.

## Future Production Infrastructure

The following are deployment-scale concerns that depend on the target infrastructure and service-level requirements, and are outside the current application scope:

- High-availability PostgreSQL with automated failover
- Automated backups / point-in-time recovery (PITR)
- TLS termination / reverse proxy
- Horizontal scaling and autoscaling
- Cloud-specific deployment configuration

## Known Limitations

- **Cloud deployment:** Not yet performed. The production Docker Compose configuration has been verified locally, but public deployment requires a cloud provider and deployment-specific infrastructure.
- **Dashboard polish:** The dashboard is functional and communicates with the authenticated API, but additional UX improvements such as loading states, error recovery, and responsive mobile layouts can be added over time.
- **High availability:** Production-scale PostgreSQL/Redis failover, automated backups, point-in-time recovery (PITR), and autoscaling depend on the target deployment infrastructure.
- **TLS termination:** Public deployments should place a TLS-terminating reverse proxy or load balancer in front of the API.

## Cloud Deployment Status

```text
Deployed: NO
Platform: N/A
Public URL: N/A
Status: Deployment-ready, not publicly deployed
```

The production configuration has been validated locally, but no public cloud deployment is claimed because cloud infrastructure has not yet been provisioned and externally verified.

## Engineering Focus

This project demonstrates practical engineering across:

- LLM/RAG evaluation and evaluation framework design
- Machine-learning model inference and NLP evaluation
- RAG quality measurement and grounding analysis
- LLM-as-a-judge and rubric-based evaluation
- Async distributed processing and background workers
- REST API and backend service development
- PostgreSQL data modeling and Alembic migrations
- Redis-based queues, job processing, retries, and idempotency
- Authentication, authorization, API-key security, and project isolation
- Redis-backed rate limiting and concurrency control
- Quality gates, baselines, and metric-aware regression detection
- CI/CD quality enforcement with GitHub Actions
- Prometheus metrics, Grafana dashboards, OpenTelemetry tracing, and structured logging
- Docker and multi-service container orchestration
- Next.js/React dashboard development and API integration
- Automated unit, integration, API, worker, security, and infrastructure testing

The central design goal is to treat **LLM quality as an engineering signal that can be measured, persisted, compared, and enforced**.

## License

MIT
