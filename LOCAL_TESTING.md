# Local Testing Guide — per phase, with Docker

Everything is testable locally in Docker before it ever reaches GCP. The test
suite itself needs **no external services** (in-memory SQLite + fake Redis), so
it runs in a single container; full-stack phases bring up real Postgres/Redis/
Mongo via Docker Compose.

## TL;DR

```bash
# Fast: run the whole backend test suite in a container (no services needed)
docker compose -f docker-compose.test.yml run --rm tests

# Full local stack (API + TimescaleDB + Redis + Mongo + Celery)
cp .env.example .env          # fill in ANTHROPIC_API_KEY etc.
docker compose up -d --build
curl http://localhost:8000/health      # {"status":"ok"}
open http://localhost:8000/docs        # Swagger UI
```

---

## Phase-by-phase local verification

Each phase has a **Docker command** and an **expected result**. Phases map to
[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

### Phase 0 — Foundation & health

```bash
docker compose up -d postgres redis mongo backend
curl -s localhost:8000/health   # → {"status":"ok"}
curl -s localhost:8000/ready    # → {"status":"ready","services":{...all "up"}}
```
✅ Pass: `/ready` shows postgres, redis, mongodb all `up`.

### Phase 1 — Auth & settings

```bash
# Unit + integration tests for crypto, auth, settings (containerized)
docker compose -f docker-compose.test.yml run --rm tests \
  pytest tests/unit/test_crypto.py tests/integration/test_auth.py tests/integration/test_settings.py -v

# Manual smoke against the running stack
curl -s -X POST localhost:8000/api/v1/auth/register \
  -H 'content-type: application/json' \
  -d '{"email":"a@b.com","password":"S3cure!Passw0rd123","full_name":"A"}'
curl -s -X POST localhost:8000/api/v1/auth/login \
  -H 'content-type: application/json' \
  -d '{"email":"a@b.com","password":"S3cure!Passw0rd123"}'
```
✅ Pass: register → 201, login → access+refresh tokens, `/api/v1/auth/me` with the
token → the user.

### Phase 2 — Market data, MCP tools & indicators

```bash
# Indicator + MCP-tool logic tests (fake provider + SQLite, no network)
docker compose -f docker-compose.test.yml run --rm tests \
  pytest tests/unit/test_indicators.py tests/integration/test_market_tools.py -v

# Exercise the MCP server's tool registry inside the backend image
docker compose exec backend python -c \
  "import asyncio; from app.mcp.server import mcp; \
   print([t.name for t in asyncio.run(mcp.list_tools())])"
```
✅ Pass: indicators within bounds; `fetch→query→compute_indicators` round-trips;
MCP server lists all 7 tools.

### Phase 3 — AI analysis pipeline (needs ANTHROPIC_API_KEY)

```bash
# Live single-exchange run against Claude + the MCP tools.
docker compose exec backend python -m app.scripts.run_analysis_once --exchange NSE
```
✅ Pass: returns a structured Top-10 `AnalysisResult` and a `RunMetadata` with
token counts. (Mock the Anthropic client to test the wiring without spend.)

### Phase 4 — Notifications

```bash
docker compose -f docker-compose.test.yml run --rm tests \
  pytest tests/integration/test_notifications.py -v
# Email/push senders use sandbox/test modes locally (no real sends).
```

### Phase 5 — Frontend (web)

```bash
docker compose --profile full up -d web
open http://localhost:3000
docker compose run --rm web pnpm test       # unit
docker compose run --rm web pnpm test:e2e   # Playwright
```

---

## Running real-service integration tests

For tests that need a real database (e.g. Alembic migration smoke test,
TimescaleDB hypertable creation):

```bash
docker compose -f docker-compose.test.yml --profile integration-db up -d \
  postgres-test redis-test mongo-test
docker compose -f docker-compose.test.yml --profile integration-db run --rm migrate-test
# → alembic upgrade head against a real TimescaleDB-enabled Postgres
```

---

## Make targets (host venv, no Docker)

```bash
make test        # pytest + coverage
make lint        # ruff
make typecheck   # mypy
make security    # bandit
```

---

## What "green" means before pushing

1. `docker compose -f docker-compose.test.yml run --rm tests` → all pass.
2. `docker compose up -d` then `/ready` → all services `up`.
3. `make lint && make typecheck && make security` → clean.
4. `kubectl kustomize deploy/gcp/gke/overlays/prod` → renders without error.
5. `docker compose -f docker-compose.test.yml config` → valid.

CI ([cloudbuild.yaml](cloudbuild.yaml)) runs step 1 on every push before building
images, so a red test suite never produces a deployable image.
