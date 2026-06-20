# AI Agent-Based Autonomous Share Market Analyzer

> Fully operational AI-powered platform that autonomously analyzes stock markets and delivers top-10 share recommendations via web, mobile, email, and push notifications. All phases complete.

---

## Screenshot

_[ dashboard screenshot placeholder ]_

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend Layer                                               │
│  ┌─────────────────────────┐  ┌──────────────────────────┐   │
│  │  Next.js 14 Web App     │  │  React Native Mobile App  │   │
│  │  (App Router, TypeScript)│  │  (Expo Router, TypeScript)│   │
│  └──────────┬──────────────┘  └──────────┬───────────────┘   │
└─────────────┼────────────────────────────┼───────────────────┘
              │  HTTPS / WebSocket          │  HTTPS / FCM
┌─────────────▼────────────────────────────▼───────────────────┐
│  Nginx Reverse Proxy                                          │
│  /api, /ws, /docs → backend:8000   /  → web:3000             │
└──────────────────────────┬────────────────────────────────────┘
                           │
┌──────────────────────────▼────────────────────────────────────┐
│  Backend Layer (Python FastAPI)                                │
│  ┌────────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │  REST API      │  │  WebSocket   │  │  Celery Workers   │  │
│  │  Auth, Settings│  │  /ws/pipeline│  │  + Celery Beat    │  │
│  │  Analysis,     │  │  /{run_id}   │  │  (RedBeat)        │  │
│  │  Performance,  │  │  Redis Pub/  │  │                   │  │
│  │  Notifications,│  │  Sub backend │  │  Tasks:           │  │
│  │  Admin         │  └──────────────┘  │  run_analysis     │  │
│  └────────────────┘                    │  dispatch_scheduled│  │
│                                        │  update_performance│  │
│                                        └───────────────────┘  │
└───────────────────────────┬────────────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────────────┐
│  AI Pipeline (multi-provider LLM)                              │
│  Anthropic: MCP + tool_runner                                  │
│  OpenAI / Gemini / Groq: YFinance + JSON prompt                │
└───────────────────────────┬────────────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────────────┐
│  Data Layer                                                    │
│  ┌───────────┐  ┌──────────────┐  ┌──────────┐  ┌──────────┐  │
│  │PostgreSQL │  │ TimescaleDB  │  │  Redis   │  │ MongoDB  │  │
│  │+ pgvector │  │ ohlcv_bars   │  │ Cache,   │  │ Full AI  │  │
│  │ Users,    │  │ fundamentals │  │ Queue,   │  │ analysis │  │
│  │ Settings, │  │ (hypertables)│  │ Pub/Sub  │  │ reports  │  │
│  │ Analysis  │  └──────────────┘  └──────────┘  └──────────┘  │
│  └───────────┘                                                 │
└────────────────────────────────────────────────────────────────┘
```

### Services (docker-compose.yml)

| Service | Image | Role |
|---|---|---|
| `postgres` | timescale/timescaledb-ha:pg16 | Primary DB + TimescaleDB hypertables |
| `redis` | redis:7.2-alpine | Celery broker, pub/sub, rate limiting, cache |
| `mongodb` | mongo:7.0 | Full AI pipeline report storage |
| `backend` | ./backend | FastAPI ASGI app |
| `celery-worker` | ./backend | Async task execution |
| `celery-beat` | ./backend | Schedule dispatcher (RedBeat) |
| `web` | ./frontend-web | Next.js dev/prod server |
| `nginx` | nginx | Reverse proxy + WebSocket upgrade |

---

## Quick Start

### Prerequisites

- Docker 26+ and Docker Compose v2.27+
- Node.js 20+ and pnpm (for local web development)
- Python 3.12+ (for local backend development)
- Expo CLI (for mobile development): `npm install -g expo-cli`

### 1. Clone and configure

```bash
cd market-analyser
cp .env.example .env
# Edit .env and fill in required keys (see Environment Setup below)
```

### 2. Start all services

```bash
docker compose up -d
```

### 3. Run database migrations

```bash
docker compose exec backend alembic upgrade head
```

This applies all 4 migrations:
- `0001_initial_schema` — users, auth, settings, analysis_runs, recommendations
- `0002_add_llm_provider_settings` — llm_provider, llm_model, llm_api_key_encrypted on user_settings
- `0003_device_push_tokens` — device_push_tokens table
- `0004_recommendation_performance` — recommendation_performance table

### 4. Access the application

| URL | Description |
|---|---|
| http://localhost:3000 | Web dashboard |
| http://localhost:8000/docs | Interactive API docs (Swagger UI) |
| http://localhost:8000/redoc | API docs (ReDoc) |

### 5. Mobile (development)

```bash
cd frontend-mobile
npx expo start
```

---

## Environment Setup

Copy `.env.example` to `.env` and fill in the values below.

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Yes | 64-byte random hex: `openssl rand -hex 64` |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://marketanalyser:PASSWORD@postgres:5432/marketanalyser` |
| `REDIS_URL` | Yes | `redis://:PASSWORD@redis:6379/0` |
| `MONGODB_URL` | Yes | `mongodb://marketanalyser:PASSWORD@mongodb:27017/marketanalyser?authSource=admin` |
| `ANTHROPIC_API_KEY` | Yes (if using Anthropic) | `sk-ant-...` |
| `SENDGRID_API_KEY` | Yes | Email notifications |
| `SENDGRID_FROM_EMAIL` | Yes | Sending address |
| `FIREBASE_CREDENTIALS` | Yes (mobile push) | Path to service account JSON or inline JSON |
| `VAPID_PRIVATE_KEY` | Yes (web push) | Generate: `python -c "from pywebpush import Vapid; Vapid().generate_keys()"` |
| `VAPID_PUBLIC_KEY` | Yes (web push) | Paired with private key above |
| `VAPID_CLAIM_EMAIL` | Yes (web push) | Contact email for VAPID |
| `SENTRY_DSN` | Recommended | Error tracking |
| `GRAFANA_PASSWORD` | Recommended | Monitoring dashboard |
| `ALPHA_VANTAGE_API_KEY` | Recommended | Market data (primary) |
| `POLYGON_API_KEY` | Recommended | Market data (secondary) |
| `NEWS_API_KEY` | Recommended | News sentiment |

JWT RS256 keypair is generated ephemerally in development. For production, set `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY` (PEM, base64 encoded) from Secret Manager.

---

## Monitoring

Start the full stack with monitoring (Prometheus + Grafana):

```bash
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d
```

| URL | Service |
|---|---|
| http://localhost:9090 | Prometheus |
| http://localhost:3001 | Grafana (login: admin / `$GRAFANA_PASSWORD`) |

Prometheus scrapes `/metrics` on the backend. Grafana is auto-provisioned with a Prometheus datasource from `infra/grafana/provisioning/datasources/prometheus.yml`.

---

## Testing

### Backend (pytest)

```bash
docker compose exec backend pytest backend/tests/ -v --cov=app --cov-report=term-missing
```

### Web frontend (type-check + lint)

```bash
cd frontend-web && pnpm tsc && pnpm lint
```

### Playwright E2E

```bash
cd frontend-web && pnpm exec playwright test
```

### CI

`.github/workflows/ci.yml` runs backend pytest and frontend `tsc` on every push and pull request.

---

## Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| AI Engine | Anthropic claude-opus-4-8 (default) | MCP + tool_runner; adaptive thinking |
| Multi-provider LLM | OpenAI, Gemini, Groq | Programmatic YFinance + JSON prompt |
| Backend | Python 3.12 + FastAPI 0.115 | Async-native, Pydantic v2 |
| Task Queue | Celery 5.4 + RedBeat | Distributed workers, dynamic schedules |
| ORM | SQLAlchemy 2 (async) | Alembic migrations |
| Web Frontend | Next.js 14 (App Router) | TypeScript strict, Server Components |
| Mobile | React Native 0.74 + Expo SDK 51 | EAS builds, Expo Router |
| Styling | Tailwind CSS + shadcn/ui | NativeWind on mobile |
| State / Data | TanStack Query v5 + Zustand | |
| Primary DB | PostgreSQL 16 + pgvector | Row-Level Security, partitioning |
| Time-Series | TimescaleDB | ohlcv_bars + fundamentals hypertables |
| Cache / Queue | Redis 7 | Pub/Sub for WebSocket, rate limiting |
| Document Store | MongoDB 7 | AI pipeline report storage |
| Auth | JWT RS256 | Ephemeral keypair (dev), Secret Manager (prod) |
| Field Encryption | AES-256-GCM (Fernet) | PII fields; HMAC blind_hash for lookup |
| Email | SendGrid | Verification, password reset, analysis reports |
| Mobile Push | Firebase FCM v1 | Per-device multicast via device_push_tokens |
| Web Push | VAPID + pywebpush | `public/sw.js` service worker |
| Proxy | Nginx | TLS termination, WebSocket upgrade, gzip |
| Monitoring | Prometheus + Grafana | Backend /metrics endpoint |
| Error Tracking | Sentry | Backend (`main.py`) + web (`sentry.client.config.ts`, `sentry.server.config.ts`, `withSentryConfig`) |
| CI/CD | GitHub Actions | `ci.yml`: pytest + tsc |
| Containers | Docker + Docker Compose | Multi-stage Dockerfiles |

---

## API Overview

| Group | Key Endpoints |
|---|---|
| **Auth** | `POST /auth/register`, `/auth/login`, `/auth/token/refresh`, `/auth/logout`, `/auth/verify-email`, `/auth/password/reset/request`, `/auth/password/reset/confirm` |
| **Users** | `GET /users/me`, `PATCH /users/me`, `DELETE /users/me` |
| **Settings** | `GET/PUT /settings`, `GET /settings/providers` |
| **Analysis** | `POST /analysis/trigger`, `GET /analysis/latest`, `GET /analysis/history`, `GET /analysis/{run_id}` |
| **WebSocket** | `WS /ws/pipeline/{run_id}` — Redis pub/sub pipeline step events |
| **Performance** | `GET /performance/summary`, `GET /performance/history` |
| **Notifications** | `POST /notifications/device-token`, `DELETE /notifications/device-token`, `GET /notifications/vapid-key`, `POST /notifications/web-push/subscribe` |
| **Admin** | `GET /admin/users`, `GET /admin/system/health`, `GET /admin/pipelines`, `GET /admin/usage`, `POST /admin/analysis/trigger/{user_id}` |
| **Markets** | `GET /markets`, `GET /markets/{exchange}/indices` |

Full specification: [API_DESIGN.md](API_DESIGN.md)

---

## Deployment

See [DEPLOYMENT_GCP.md](DEPLOYMENT_GCP.md) for production deployment on Google Cloud Platform (Cloud Run, Cloud SQL, Memorystore, Secret Manager).

---

## Documentation Index

| Document | Description |
|---|---|
| [REQUIREMENTS.md](REQUIREMENTS.md) | Functional & non-functional requirements |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design and component details |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Phased implementation roadmap (all phases complete) |
| [TECH_STACK.md](TECH_STACK.md) | Technology decisions with rationale |
| [SECURITY.md](SECURITY.md) | Security policies and controls |
| [API_DESIGN.md](API_DESIGN.md) | REST and WebSocket API specification |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) | Data models and schema |
| [AGENT_DESIGN.md](AGENT_DESIGN.md) | AI multi-agent architecture |
