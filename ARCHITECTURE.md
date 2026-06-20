# Architecture Document — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Date**: 2026-06-18

---

## 1. System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                                  │
│                                                                       │
│   ┌─────────────────────────┐    ┌──────────────────────────────┐   │
│   │    Next.js 14 Web App   │    │  React Native / Expo Mobile  │   │
│   │    (TypeScript, SSR)    │    │       (iOS + Android)        │   │
│   │                         │    │                              │   │
│   │  Dashboard              │    │  (tabs)/dashboard            │   │
│   │  Recommendations        │    │  (tabs)/history              │   │
│   │  History                │    │  recommendation/[id]         │   │
│   │  Settings               │    │  (tabs)/settings             │   │
│   └──────────┬──────────────┘    └──────────┬───────────────────┘   │
└──────────────┼────────────────────────────── ┼ ───────────────────┘
               │ HTTPS/REST + WebSocket         │ HTTPS/REST + FCM
┌──────────────▼────────────────────────────── ▼ ───────────────────┐
│                      EDGE / GATEWAY LAYER                           │
│                                                                      │
│         ┌────────────────────────────────────────┐                  │
│         │         Nginx (Reverse Proxy)           │                  │
│         │  - TLS termination (Let's Encrypt)     │                  │
│         │  - Load balancing (least-conn)         │                  │
│         │  - Rate limiting (nginx-limit-req)     │                  │
│         │  - Static asset serving (web)          │                  │
│         │  - WebSocket upgrade                   │                  │
│         └───────────────────┬────────────────────┘                  │
└─────────────────────────────┼──────────────────────────────────────┘
                              │
┌─────────────────────────────▼──────────────────────────────────────┐
│                       API LAYER                                      │
│                                                                      │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │              FastAPI Application (Python 3.12)             │    │
│   │                                                             │    │
│   │  ┌─────────────┐  ┌──────────────┐  ┌───────────────────┐ │    │
│   │  │  REST API   │  │  WebSocket   │  │  Background Jobs  │ │    │
│   │  │  /api/v1/*  │  │  /ws/*       │  │  (Celery tasks)   │ │    │
│   │  └──────┬──────┘  └──────┬───────┘  └─────────┬─────────┘ │    │
│   │         │                │                     │            │    │
│   │  ┌──────▼──────────────── ▼─────────────────── ▼─────────┐ │    │
│   │  │                  Service Layer                          │ │    │
│   │  │  AuthService │ RecommendationService │ NotificationSvc │ │    │
│   │  └────────────────────────────┬────────────────────────────┘ │   │
│   └─────────────────────────────── ┼──────────────────────────────┘   │
└──────────────────────────────────── ┼ ─────────────────────────────┘
                                      │
┌─────────────────────────────────── ▼ ─────────────────────────────┐
│                    AI ORCHESTRATION LAYER                           │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │             Analysis Pipeline Orchestrator                   │   │
│  │                                                              │   │
│  │  Phase 1 ──► MarketDataAgent                                │   │
│  │                    │                                         │   │
│  │  Phase 2 ──► [TechnicalAgent ║ FundamentalAgent ║           │   │
│  │               SentimentAgent ║ MacroContextAgent] (parallel) │   │
│  │                    │                                         │   │
│  │  Phase 3 ──► RecommendationEngineAgent                      │   │
│  │                    │                                         │   │
│  │  Phase 4 ──► [ReportGenerationAgent ║ NotificationAgent]    │   │
│  │                                   (parallel)                 │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                         │                                            │
│            Anthropic Claude API (claude-opus-4-8)                   │
└──────────────────────────────────────────────────────────────────── ┘
                          │
┌─────────────────────────▼──────────────────────────────────────────┐
│                       DATA LAYER                                     │
│                                                                      │
│  ┌───────────────┐  ┌─────────────┐  ┌──────────┐  ┌───────────┐  │
│  │  PostgreSQL   │  │ TimescaleDB │  │  Redis   │  │  MongoDB  │  │
│  │  (Primary)    │  │ (Timeseries)│  │  (Cache/ │  │ (AI Docs) │  │
│  │               │  │             │  │  Queue)  │  │           │  │
│  │ users         │  │ market_data │  │ sessions │  │ analysis  │  │
│  │ settings      │  │ indicators  │  │ cache    │  │ reports   │  │
│  │ recommendations│  │ price_hist  │  │ rate_lim │  │ news_data │  │
│  │ run_logs      │  │             │  │ ws_pub   │  │           │  │
│  └───────────────┘  └─────────────┘  └──────────┘  └───────────┘  │
└──────────────────────────────────────────────────────────────────── ┘
                          │
┌─────────────────────────▼──────────────────────────────────────────┐
│                   EXTERNAL SERVICES LAYER                            │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  ┌────────┐  │
│  │ Alpha Vantage│  │  Polygon.io  │  │  NewsAPI    │  │ Reddit │  │
│  │   (OHLCV,   │  │  (Real-time) │  │  (Articles) │  │  API   │  │
│  │ fundamentals)│  │              │  │             │  │        │  │
│  └──────────────┘  └──────────────┘  └─────────────┘  └────────┘  │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────────────┐  │
│  │   SendGrid   │  │  Firebase    │  │  Google / Apple OAuth2  │  │
│  │   (Email)    │  │   (FCM Push) │  │  (Social Login)         │  │
│  └──────────────┘  └──────────────┘  └─────────────────────────┘  │
└──────────────────────────────────────────────────────────────────── ┘
```

---

## 2. Component Details

### 2.1 Frontend — Web App (Next.js 14)

| Aspect | Decision |
|---|---|
| Framework | Next.js 14 App Router |
| Language | TypeScript 5 (strict mode) |
| Styling | Tailwind CSS 3.4 + shadcn/ui |
| State | Zustand (global) + React state (local) |
| Data fetching | TanStack Query v5 |
| Charts | Recharts 2.x via Tremor |
| Forms | React Hook Form + Zod |
| Real-time | WebSocket (native browser API) |
| Auth | JWT tokens stored in httpOnly cookies |
| Testing | Vitest + React Testing Library + Playwright |
| Deployment | Docker container → Nginx |

**Key Architectural Decisions**:

1. **Server Components by default**: Next.js App Router means the initial page HTML is rendered server-side using Server Components, reducing client bundle size. Components that need interactivity are marked `"use client"`.

2. **httpOnly cookie for JWT**: Access tokens are stored in httpOnly, Secure, SameSite=Strict cookies — not localStorage — to prevent XSS token theft. Refresh token rotation happens silently in the Next.js middleware.

3. **API Client abstraction**: All backend communication goes through `src/lib/apiClient.ts`, which adds the auth header, handles 401 refresh flows, and throws typed errors.

### 2.2 Frontend — Mobile App (React Native / Expo)

| Aspect | Decision |
|---|---|
| Framework | React Native 0.74 + Expo SDK 51 |
| Routing | Expo Router (file-based) |
| Language | TypeScript 5 (strict mode) |
| Styling | NativeWind 4 (Tailwind on RN) |
| UI Components | React Native Paper |
| Push Notifications | Expo Notifications (FCM/APNs bridge) |
| Auth storage | Expo SecureStore (encrypted keychain) |
| Navigation | Expo Router Tabs |
| Animations | React Native Reanimated 3 |
| Testing | Jest + React Native Testing Library + Detox |
| Deployment | EAS Build (Expo Application Services) |

**Key Architectural Decisions**:

1. **Shared code workspace**: Types, API client, Zod schemas are in `packages/shared/` — consumed by both web and mobile to eliminate duplication.

2. **Expo SecureStore for tokens**: JWT tokens on mobile are stored in the OS keychain (iOS) or Keystore (Android) via Expo SecureStore — never AsyncStorage.

3. **FCM via Expo Notifications**: Expo's notification infrastructure bridges Firebase Cloud Messaging (Android) and APNs (iOS) with a unified API.

### 2.3 Backend — FastAPI

| Aspect | Decision |
|---|---|
| Framework | FastAPI 0.115 |
| Runtime | Python 3.12 (asyncio) |
| ASGI server | Uvicorn with Gunicorn |
| ORM | SQLAlchemy 2.0 (async) |
| Migrations | Alembic |
| Task queue | Celery 5.4 + RedBeat (dynamic scheduling) |
| Schema validation | Pydantic v2 |
| Logging | structlog (JSON output) |
| Tracing | OpenTelemetry |
| Auth | Python-jose (JWT), passlib (bcrypt) |

**API Versioning**: All routes are prefixed `/api/v1/`. Version 2 routes will be `/api/v2/` — old versions deprecated with 6-month sunset notices.

### 2.4 AI Agent Orchestration

The orchestration layer is a pure Python module (`backend/app/agents/`) that:

1. Receives a pipeline job from Celery (triggered by Celery Beat at the user's scheduled time)
2. Runs agents in phases — some sequential (Phase 1 must finish before Phase 2), some parallel
3. Broadcasts progress via WebSocket (Redis Pub/Sub → WebSocket gateway)
4. Persists results to PostgreSQL (recommendations) and MongoDB (full analysis report)
5. Triggers notifications via notification service

**Agent Communication Pattern**: Agents do not communicate directly. They each read from and write to a shared `PipelineState` object that the Orchestrator manages. This prevents cascading failures and enables partial-failure recovery.

**Token Budget Management**: Each agent is allocated a maximum token budget. The Orchestrator tracks cumulative usage and can terminate the pipeline gracefully if 90% of the daily token budget is consumed.

### 2.5 Data Layer

#### PostgreSQL 16 (Primary OLTP)

Stores: users, authentication data, user settings, recommendation records, pipeline run logs.

Key properties:
- Connection pooling via PgBouncer (100 server connections max)
- Read replica for dashboard queries
- `pgvector` extension for AI embedding storage (future)
- TimescaleDB extension on the same cluster for time-series data

#### TimescaleDB (Time-Series Market Data)

Hypertable: `market_prices` (time-partitioned by `timestamp`, space-partitioned by `symbol`).

- Auto-compression after 7 days
- Continuous aggregates for daily/weekly OHLCV roll-ups
- Data retention policy: raw 5-min data retained 90 days; daily data retained 10 years

#### Redis 7 (Cache + Message Queue)

Usage:
- **Session store**: User session data (TTL = 15 min access token lifetime)
- **Response cache**: Market data API responses (TTL = 15 min), news (TTL = 60 min)
- **Rate limiting**: Sliding window counters per IP and per user
- **Celery broker + result backend**: Task queue and results
- **RedBeat**: Dynamic schedule storage (replaces Celery Beat's database)
- **WebSocket Pub/Sub**: Pipeline progress events broadcast to WebSocket gateway

#### MongoDB 7 (Document Store)

Stores: complete AI agent outputs (large JSON documents), news articles, unstructured sentiment data.

- Collection: `analysis_runs` — full pipeline context per run
- Collection: `news_cache` — raw news articles indexed by symbol + date
- Collection: `sentiment_snapshots` — Reddit/Twitter sentiment at analysis time
- Indexed on: `user_id`, `exchange`, `analysis_date` for fast dashboard queries

---

## 3. Security Architecture

See [SECURITY.md](SECURITY.md) for full detail.

```
Request Flow with Security Layers:

User Request
     │
     ▼
[TLS 1.3 — Nginx]
     │
     ▼
[Rate Limit — Nginx / slowapi]
     │
     ▼
[CORS Check — FastAPI middleware]
     │
     ▼
[Request ID injection — middleware]
     │
     ▼
[JWT Validation — dependency]
     │
     ▼
[Authorization (RBAC) — route guard]
     │
     ▼
[Input Validation — Pydantic]
     │
     ▼
[Business Logic — Service layer]
     │
     ▼
[Parameterized Query — SQLAlchemy]
     │
     ▼
[Response — sanitized output schema]
```

---

## 4. Notification Architecture

```
Analysis Pipeline Complete
         │
         ▼
  NotificationService
    ┌────┴────┐
    │         │
    ▼         ▼
 Email       Push
(SendGrid) (Multi-channel)
             │
    ┌─────── ┴ ──────────┐
    │                     │
    ▼                     ▼
  FCM                Web Push
(Firebase)           (VAPID)
 Mobile              Browser
 APNs                SW API
```

**Delivery Guarantee**: Celery task with at-least-once delivery. Notification status tracked in PostgreSQL. Failed deliveries retried with exponential backoff (3 attempts over 30 min). After exhaustion: dead-letter queue + admin alert.

---

## 5. Real-Time Data Flow (WebSocket)

```
Celery Worker (AI Pipeline Running)
         │  
         │  publishes events to Redis channel: "pipeline:{user_id}"
         ▼
       Redis
         │
         │  WebSocket gateway subscribes to Redis channel
         ▼
   WebSocket Gateway (FastAPI)
         │
         │  forwards to active WebSocket connections for user_id
         ▼
  Browser / Mobile App
    (live progress updates)
```

**WebSocket Events**:
```json
{ "type": "analysis.started",         "run_id": "...", "timestamp": "..." }
{ "type": "analysis.agent_started",   "run_id": "...", "agent": "market_data" }
{ "type": "analysis.agent_complete",  "run_id": "...", "agent": "market_data" }
{ "type": "analysis.complete",        "run_id": "...", "summary": {...} }
{ "type": "analysis.failed",          "run_id": "...", "error": "..." }
```

---

## 6. Deployment Architecture (Docker Compose — Dev / Docker Swarm / K8s — Prod)

```
docker-compose services:
  postgres        — PostgreSQL 16 + TimescaleDB extension
  redis           — Redis 7
  mongodb         — MongoDB 7
  backend         — FastAPI (uvicorn, 4 workers)
  celery-worker   — AI analysis workers (2 replicas)
  celery-beat     — RedBeat scheduler (1 replica, singleton)
  frontend-web    — Next.js (Node.js 20)
  nginx           — Reverse proxy + TLS
  prometheus      — Metrics scraping
  grafana         — Dashboard
```

**Production scaling targets**:

| Service | Instances | Notes |
|---|---|---|
| FastAPI | 3+ | Stateless, horizontal scale |
| Celery AI workers | 2–10 | Scale on queue depth, 1 task per worker |
| Celery Beat | 1 | Must be singleton (RedBeat ensures this) |
| PostgreSQL | 1 primary + 1 replica | Failover via Patroni |
| Redis | 3-node cluster | Sentinel or Redis Cluster |
| MongoDB | 3-node replica set | Standard RS |

---

## 7. CI/CD Pipeline

```
Developer Push
     │
     ▼
GitHub Actions — PR Checks
  ├── Backend: ruff lint, mypy type check, pytest (unit + integration)
  ├── Frontend Web: tsc, eslint, vitest, Playwright
  └── Mobile: tsc, eslint, jest

Merge to main
     │
     ▼
GitHub Actions — Build & Deploy
  ├── Docker image build (multi-stage)
  ├── Push to ECR / Docker Hub
  ├── Run DB migrations (alembic upgrade head)
  └── Rolling deploy to production
```

---

## 8. Monitoring & Observability

| Signal | Tool | Key Metrics |
|---|---|---|
| Metrics | Prometheus + Grafana | API latency P95, queue depth, error rate, token usage |
| Traces | OpenTelemetry + Jaeger | Pipeline execution trace per agent |
| Logs | structlog → ELK / Loki | Structured JSON with correlation_id |
| Errors | Sentry | Frontend JS errors, backend exceptions |
| Uptime | Uptime Robot / Better Stack | Endpoint health checks every 60s |
| Alerts | Grafana Alerting → PagerDuty | Error rate > 1%, pipeline failure, queue backup |
