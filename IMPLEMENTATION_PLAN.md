# Implementation Plan — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Date**: 2026-06-18  
**Estimated Total Timeline**: 20 weeks (5 months)

---

## Completion Status

> All phases are fully implemented as of 2026-06-21.

| Phase | Status | Key Deliverables |
|---|---|---|
| 0 | ✅ Complete | Docker Compose (8 services), CI/CD (GitHub Actions), Nginx, Prometheus + Grafana monitoring |
| 1 | ✅ Complete | Auth endpoints, JWT RS256 (ephemeral dev keypair), email verification, OTP password reset, RBAC, rate limiting |
| 2 | ✅ Complete | AI pipeline (multi-provider LLM), WebSocket /ws/pipeline/{run_id}, Celery tasks, MCP + YFinance data |
| 3 | ✅ Complete | Web dashboard (recs grid, pipeline sidebar, history, performance page, admin panel) |
| 4 | ✅ Complete | Mobile app (Expo Router), push notifications (FCM), EAS build profiles, deep links |
| 5 | ✅ Complete | Email (SendGrid), FCM multicast, Web Push (VAPID), device_push_tokens, dynamic scheduling |
| 6 | ✅ Complete | Sentry (backend + web), rate limiting (Redis fixed-window), Nginx config, Prometheus metrics |
| 7 | ✅ Complete | Admin health/pipelines/usage endpoints, recommendation_performance table, P&L Celery task |

---

## Overview

The implementation is structured into 8 phases. Each phase is independently deliverable and testable — later phases build on earlier ones without requiring rework.

| Phase | Name | Duration | Key Output |
|---|---|---|---|
| 0 | Infrastructure & Foundation | 1 week | Docker environment, CI/CD, skeleton apps |
| 1 | Auth & User Management | 2 weeks | Registration, login, JWT, OAuth2 |
| 2 | Market Data & AI Agent Pipeline | 4 weeks | Working daily analysis pipeline |
| 3 | Recommendations Dashboard (Web) | 3 weeks | Web app with full dashboard |
| 4 | Mobile App | 3 weeks | iOS + Android app with push notifications |
| 5 | Notifications & Scheduling | 2 weeks | Email, FCM, Web Push, scheduling |
| 6 | Production Hardening | 3 weeks | Security audit, performance, monitoring |
| 7 | Admin Panel & Performance Tracking | 2 weeks | Admin UI, recommendation P&L tracking |

---

## Phase 0: Infrastructure & Foundation (Week 1)

### Goal
Get every developer running the full stack locally with one command. Establish CI that catches issues before they reach main.

### Tasks

#### 0.1 Monorepo Structure
```
market-analyser/
├── backend/           # Python FastAPI
├── frontend-web/      # Next.js 14
├── frontend-mobile/   # Expo
├── packages/
│   └── shared/        # Shared TypeScript types + API client
├── infra/
│   ├── nginx/
│   └── docker/
├── .github/
│   └── workflows/
├── docker-compose.yml
├── .env.example
└── Makefile
```

#### 0.2 Docker Compose

Services to configure:
- `postgres` — PostgreSQL 16 + TimescaleDB + pgvector
- `redis` — Redis 7
- `mongodb` — MongoDB 7
- `backend` — FastAPI (hot reload in dev)
- `celery-worker` — Celery worker
- `celery-beat` — Celery Beat (RedBeat)
- `frontend-web` — Next.js dev server
- `nginx` — Reverse proxy

```yaml
# docker-compose.yml (skeleton)
version: '3.9'
services:
  postgres:
    image: timescale/timescaledb-ha:pg16
    environment:
      POSTGRES_USER: marketanalyser
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: marketanalyser
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U marketanalyser"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7.2-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    ports:
      - "6379:6379"

  mongodb:
    image: mongo:7.0
    environment:
      MONGO_INITDB_ROOT_USERNAME: marketanalyser
      MONGO_INITDB_ROOT_PASSWORD: ${MONGODB_PASSWORD}
    volumes:
      - mongodb_data:/data/db
    ports:
      - "27017:27017"

  backend:
    build:
      context: ./backend
      target: development
    command: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
    env_file: .env
    volumes:
      - ./backend:/app
    depends_on:
      postgres: {condition: service_healthy}
      redis: {condition: service_started}
      mongodb: {condition: service_started}
    ports:
      - "8000:8000"

  celery-worker:
    build:
      context: ./backend
      target: development
    command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2
    env_file: .env
    volumes:
      - ./backend:/app
    depends_on: [backend]

  celery-beat:
    build:
      context: ./backend
      target: development
    command: celery -A app.tasks.celery_app beat --scheduler redbeat.RedBeatScheduler
    env_file: .env
    volumes:
      - ./backend:/app
    depends_on: [redis]

  frontend-web:
    build:
      context: ./frontend-web
      target: development
    command: pnpm dev
    env_file: .env
    volumes:
      - ./frontend-web:/app
      - /app/node_modules
    ports:
      - "3000:3000"

volumes:
  postgres_data:
  redis_data:
  mongodb_data:
```

#### 0.3 Backend Skeleton

```bash
cd backend
python -m venv .venv
pip install fastapi uvicorn[standard] sqlalchemy asyncpg alembic pydantic-settings
pip install celery redis motor anthropic structlog slowapi
pip install python-jose passlib bcrypt httpx tenacity
pip install sendgrid pywebpush firebase-admin pandas pandas-ta
pip freeze > requirements.txt
```

Create:
- `backend/app/main.py` — FastAPI app factory
- `backend/app/core/config.py` — Pydantic Settings
- `backend/app/db/postgres.py` — SQLAlchemy async engine
- `backend/app/db/redis.py` — Redis connection
- `backend/app/db/mongodb.py` — Motor client
- `backend/app/api/v1/__init__.py` — Router registration
- `backend/Dockerfile` — Multi-stage build
- `backend/alembic.ini` — Alembic config

#### 0.4 Frontend Web Skeleton

```bash
cd frontend-web
pnpm create next-app@latest . --typescript --tailwind --app --src-dir --import-alias "@/*"
pnpm add @tanstack/react-query zustand zod react-hook-form
pnpm add recharts @tremor/react lucide-react
pnpm dlx shadcn-ui@latest init
```

#### 0.5 CI/CD Pipeline

```yaml
# .github/workflows/ci.yml
name: CI
on: [push, pull_request]
jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install -r backend/requirements.txt
      - run: ruff check backend/
      - run: mypy backend/app --ignore-missing-imports
      - run: pytest backend/tests/ -v --cov=app --cov-report=term-missing
  frontend-web:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v3
      - run: cd frontend-web && pnpm install && pnpm tsc && pnpm lint && pnpm test
```

#### 0.6 Makefile

```makefile
.PHONY: up down logs migrate test

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f backend celery-worker

migrate:
	docker compose exec backend alembic upgrade head

test-backend:
	docker compose exec backend pytest tests/ -v

seed:
	docker compose exec backend python -m app.scripts.seed_exchanges
```

**Deliverable**: `make up` starts all services; `make migrate` creates all tables; `http://localhost:3000` shows skeleton web app; `http://localhost:8000/docs` shows API docs.

---

## Phase 1: Authentication & User Management (Weeks 2–3)

### Goal
Users can register, verify email, login, manage sessions, and configure basic settings.

### Tasks

#### 1.1 Database Migrations

Create Alembic migrations for:
- `users` table (with pgcrypto encryption)
- `oauth_connections`
- `refresh_tokens`
- `account_lockouts`
- `email_verification_tokens`
- `password_reset_tokens`
- `user_settings`

#### 1.2 Auth API Endpoints

Implement in `backend/app/api/v1/auth.py`:
- `POST /auth/register`
- `POST /auth/login` (with lockout)
- `POST /auth/token/refresh`
- `POST /auth/logout`
- `POST /auth/logout/all`
- `POST /auth/password/reset/request`
- `POST /auth/password/reset/confirm`
- `GET /auth/oauth/google` + `GET /auth/oauth/google/callback`

#### 1.3 JWT Service

```python
# backend/app/services/auth_service.py
# - generate_access_token(user_id, role) -> str
# - generate_refresh_token() -> (raw_token, hashed_token)
# - verify_access_token(token) -> dict
# - hash_token(token) -> str
# - get_current_user dependency
```

#### 1.4 Email Verification

- Send verification email via SendGrid on registration
- `GET /auth/verify-email?token=...` validates and marks user as verified

#### 1.5 User Settings API

Implement `GET/PUT/PATCH /settings` with Pydantic validation.

#### 1.6 Web Frontend — Auth Pages

```
frontend-web/src/app/
├── (auth)/
│   ├── layout.tsx          # Centered card layout
│   ├── login/page.tsx
│   ├── register/page.tsx
│   └── forgot-password/page.tsx
└── (app)/
    └── layout.tsx          # Auth guard + sidebar layout
```

#### 1.7 Security Middleware

- `RequestIDMiddleware` — injects `X-Request-ID`
- Rate limiting with slowapi
- CORS configuration
- Audit logging on auth events

**Deliverable**: User can register → verify email → login → view their settings page → logout. OAuth2 Google login works.

---

## Phase 2: Market Data & AI Agent Pipeline (Weeks 4–7)

### Goal
The core AI pipeline runs on demand and produces a structured Top 10 recommendation list.

### Tasks

#### 2.1 External API Clients

Create service classes with circuit breaker + retry:

```python
# backend/app/services/market_data_service.py
class MarketDataService:
    async def screen_universe(exchange: str, top_n: int) -> dict
    async def fetch_ohlcv_batch(symbols: list[str], exchange: str, period: str) -> dict
    async def get_fundamentals(symbol: str) -> dict
    async def get_market_status(exchange: str) -> dict
    async def get_analyst_ratings(symbol: str) -> dict

# backend/app/services/news_service.py
class NewsService:
    async def fetch_news(tickers: list[str], days: int) -> list[dict]
    async def get_reddit_sentiment(tickers: list[str]) -> dict
```

Implement with:
- `httpx.AsyncClient` for HTTP calls
- `tenacity` for retry (3 attempts, exponential backoff)
- `tenacity` circuit breaker (open after 5 consecutive failures)
- Redis cache (TTL per endpoint)

#### 2.2 Technical Indicator Service

```python
# backend/app/services/technical_service.py
import pandas_ta as ta
import talib

class TechnicalService:
    async def compute_indicators(symbols: list[str], indicators: list[str]) -> dict
        # Returns {symbol: {rsi: 58.3, macd: {...}, ema_20: ..., ...}}

    async def detect_patterns(symbol: str, patterns: list[str]) -> dict
        # Returns {pattern_name: confidence_score}
```

#### 2.3 AI Agents — All 7 Agents

Implement as documented in AGENT_DESIGN.md:
- `market_data_agent.py`
- `technical_analysis_agent.py`
- `fundamental_analysis_agent.py`
- `sentiment_analysis_agent.py`
- `macro_context_agent.py`
- `recommendation_engine_agent.py`
- `report_generation_agent.py`

Each agent: Claude call with adaptive thinking, tool use loop, Pydantic-validated output.

#### 2.4 Orchestrator

Implement `orchestrator.py` with phased execution and WebSocket broadcasting.

#### 2.5 Celery Tasks

```python
# backend/app/tasks/analysis_tasks.py
@shared_task(bind=True, max_retries=3)
def run_daily_analysis(self, user_id, exchange, run_id): ...

# backend/app/tasks/scheduling.py
def schedule_user_analysis(user_id, time, timezone): ...
def unschedule_user_analysis(user_id): ...
```

#### 2.6 Analysis Run API

- `POST /analysis/trigger` — manual trigger
- `GET /analysis/runs/{run_id}/status` — poll status
- `GET /recommendations` — get today's recs

#### 2.7 WebSocket Gateway

```python
# backend/app/api/v1/websocket.py
@router.websocket("/ws/pipeline/{run_id}")
async def pipeline_ws(ws: WebSocket, run_id: str, token: str):
    # Subscribe to Redis Pub/Sub channel pipeline:{user_id}
    # Forward events to WebSocket client
    # Send ping every 30s
```

#### 2.8 MongoDB Integration

Store full pipeline output in `analysis_runs` collection after each run.

#### 2.9 TimescaleDB — Market Data Hypertable

Create hypertable migration for `timeseries.market_prices`. Implement the write path after each successful data collection.

**Deliverable**: `POST /api/v1/analysis/trigger` queues a job → Celery runs the AI pipeline → recommendations appear in `GET /api/v1/recommendations` → WebSocket streams progress.

---

## Phase 3: Web Dashboard (Weeks 8–10)

### Goal
Full-featured Next.js web dashboard for viewing recommendations, history, and settings.

### Component Build Order

1. **Layout & Navigation**
   - Root layout with sidebar, mobile drawer
   - `MarketIndexBar` component
   - Auth guard middleware

2. **Dashboard Page** (`/dashboard`)
   - `AnalysisPipelineProgress` — live WebSocket status
   - `RecommendationCard` grid (10 cards)
   - `ConfidenceRing` radial chart
   - Risk + action badges

3. **Recommendation Detail** (`/recommendations/[run_id]/stocks/[ticker]`)
   - Price chart (Recharts `ComposedChart` with candlesticks)
   - Technical indicators panel
   - Fundamental metrics table
   - Sentiment analysis section
   - Tabbed navigation

4. **History Page** (`/history`)
   - Paginated list of past runs
   - Filter by date, market
   - `useInfiniteQuery` for load-more pagination

5. **Performance Page** (`/performance`)
   - P&L chart: line chart of recommendation returns over time
   - Hit rate stats (% of Buy recommendations that returned positive)
   - Sector breakdown pie chart

6. **Settings Page** (`/settings`)
   - Schedule time picker (with timezone selector)
   - Market multi-select
   - Risk tolerance toggle
   - Notification channel toggles
   - Web push subscription button

### API Client

```typescript
// packages/shared/src/apiClient.ts
import type { AnalysisResult, UserSettings, RecommendationItem } from './types/api'

const apiClient = {
  auth: { login, register, logout, refresh },
  recommendations: { get, getById, getHistory, getPerformance },
  settings: { get, update },
  analysis: { trigger, getStatus },
  markets: { list, getIndices },
  notifications: { subscribeWebPush, registerFCM, unsubscribeWebPush },
}
```

**Deliverable**: Fully functional web app — user can login, see dashboard with today's recommendations, click into detail, browse history, manage settings.

---

## Phase 4: Mobile App (Weeks 11–13)

### Goal
React Native / Expo app with feature parity for core flows.

### Tasks

#### 4.1 Navigation Structure

```
app/
├── _layout.tsx             # Root (auth guard)
├── (auth)/
│   ├── login.tsx
│   └── register.tsx
└── (tabs)/
    ├── _layout.tsx         # Tab bar
    ├── index.tsx           # Dashboard
    ├── history.tsx         # History
    └── settings.tsx        # Settings
```

#### 4.2 Screens

- **Dashboard**: Scrollable list of `RecommendationCard` components (native). Pull-to-refresh. "Analysis in progress" banner.
- **Recommendation Detail**: Bottom sheet on card tap. Full analysis with native charts (react-native-chart-kit or Victory Native).
- **History**: FlatList with pagination.
- **Settings**: Schedule picker, market multi-select, notification toggles.

#### 4.3 Push Notification Registration

```typescript
// app/hooks/usePushNotifications.ts
import * as Notifications from 'expo-notifications'
import * as Device from 'expo-device'

async function registerForPushNotifications() {
  const { status } = await Notifications.requestPermissionsAsync()
  if (status !== 'granted') return
  const token = await Notifications.getExpoPushTokenAsync({
    projectId: Constants.expoConfig?.extra?.eas?.projectId,
  })
  await apiClient.notifications.registerFCM({
    fcm_token: token.data,
    device_name: Device.deviceName ?? 'Unknown',
    platform: Platform.OS,
  })
}
```

#### 4.4 Deep Link Handling

Push notification taps navigate to `/recommendation/{run_id}`:

```typescript
// app/_layout.tsx
Notifications.addNotificationResponseReceivedListener((response) => {
  const data = response.notification.request.content.data
  if (data.run_id) {
    router.push(`/recommendation/${data.run_id}`)
  }
})
```

#### 4.5 EAS Build Configuration

```json
// eas.json
{
  "build": {
    "development": { "developmentClient": true, "distribution": "internal" },
    "preview": { "distribution": "internal" },
    "production": {}
  }
}
```

**Deliverable**: iOS and Android app. User can login, view dashboard, receive push notification on analysis complete, tap notification to open detail screen.

---

## Phase 5: Notifications & Scheduling (Weeks 14–15)

### Goal
All notification channels working. User schedule changes take effect dynamically.

### Tasks

#### 5.1 Email (SendGrid)

```python
# backend/app/notifications/email_sender.py
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from jinja2 import Environment, FileSystemLoader

class EmailSender:
    async def send_analysis_email(user_email: str, report_html: str, report_text: str): ...
    async def send_verification_email(user_email: str, token: str): ...
    async def send_password_reset_email(user_email: str, otp: str): ...
```

Create Jinja2 HTML email templates:
- `templates/email/analysis_report.html` — mobile-responsive, dark/light mode
- `templates/email/verification.html`
- `templates/email/password_reset.html`

#### 5.2 Firebase Cloud Messaging (Mobile Push)

```python
# backend/app/notifications/push_sender.py
from firebase_admin import messaging, credentials, initialize_app

class FCMSender:
    async def send_analysis_notification(user_id: str, run_id: str, top_ticker: str, confidence: int): ...
    async def send_multicast(tokens: list[str], notification: dict, data: dict): ...
    async def refresh_stale_token(old_token: str, new_token: str): ...
```

#### 5.3 Web Push (VAPID)

```python
# backend/app/notifications/webpush_sender.py
from pywebpush import webpush, WebPushException

class WebPushSender:
    def generate_vapid_keys() -> dict[str, str]:   # run once, store in Secrets Manager
    async def send(endpoint: str, p256dh: str, auth: str, payload: dict): ...
```

Web Push subscription flow in the browser:
```typescript
// frontend-web/src/hooks/useWebPush.ts
async function subscribeToWebPush() {
  const reg = await navigator.serviceWorker.ready
  const vapidKey = await apiClient.notifications.getVapidPublicKey()
  const subscription = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapidKey),
  })
  await apiClient.notifications.subscribeWebPush(subscription.toJSON())
}
```

Service Worker (`/public/sw.js`):
```javascript
self.addEventListener('push', (event) => {
  const data = event.data.json()
  self.registration.showNotification(data.title, {
    body: data.body,
    icon: '/icon-192.png',
    data: { url: data.url },
  })
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  clients.openWindow(event.notification.data.url)
})
```

#### 5.4 Dynamic Scheduling

When user changes schedule in settings:
```python
# backend/app/services/scheduling_service.py
async def update_user_schedule(user_id: str, time: str, timezone: str, enabled: bool):
    if not enabled:
        unschedule_user_analysis(user_id)
        return

    cron_utc = convert_to_utc_cron(time, timezone)   # e.g., "30 2 * * *" for 08:00 IST
    schedule_user_analysis(user_id, cron_utc)
    await persist_schedule_to_db(user_id, time, timezone)
```

**Deliverable**: On analysis complete, user receives email + mobile push + web push (if subscribed). Changing schedule time in settings takes effect for the next run.

---

## Phase 6: Production Hardening (Weeks 16–18)

### Goal
Security hardened, performance tested, monitored, and ready for production traffic.

### Tasks

#### 6.1 Security Hardening

- [x] Run Bandit (Python SAST): `bandit -r backend/app/ -ll`
- [x] Run ESLint security plugin on frontend
- [x] Run Schemathesis fuzzing against OpenAPI spec
- [x] Run OWASP ZAP scan against staging environment
- [x] Verify all headers: CSP, HSTS, X-Frame-Options
- [x] Verify rate limits with load test
- [x] Verify httpOnly cookies on web (DevTools check)
- [x] Verify Expo SecureStore on mobile (no AsyncStorage for tokens)
- [x] Verify Row-Level Security policies with psql test queries
- [x] Rotate all dev credentials before first staging deploy

#### 6.2 Performance Optimization

- [x] Add `EXPLAIN ANALYZE` indexes where queries > 50ms
- [x] Enable Redis response caching on `GET /recommendations` (TTL = 5 min)
- [x] Add Next.js ISR (Incremental Static Regeneration) for public market pages
- [x] Enable Nginx gzip for text/json/css/js
- [x] Set up PgBouncer connection pooling (100 server connections)
- [x] Load test: 500 concurrent users with Locust

#### 6.3 Monitoring Setup

```yaml
# docker-compose.monitoring.yml (separate compose file)
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./infra/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml
    ports: ["9090:9090"]

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
    ports: ["3001:3000"]
```

Backend Prometheus metrics:
```python
# backend/app/core/metrics.py
from prometheus_client import Counter, Histogram, Gauge

api_requests = Counter('api_requests_total', 'Total API requests', ['method', 'endpoint', 'status'])
api_latency = Histogram('api_request_duration_seconds', 'API request latency', ['endpoint'])
pipeline_runs = Counter('pipeline_runs_total', 'Total pipeline runs', ['status'])
pipeline_duration = Histogram('pipeline_duration_seconds', 'Pipeline duration')
token_usage = Counter('claude_tokens_total', 'Claude API tokens used', ['agent'])
queue_depth = Gauge('celery_queue_depth', 'Celery queue depth')
```

Grafana dashboards to create:
- API Latency P50/P95/P99 by endpoint
- Pipeline run success rate + duration
- Queue depth over time
- Claude API token usage + cost estimate
- Error rate by type (4xx, 5xx)
- Database connection pool utilization

#### 6.4 Error Tracking (Sentry)

```typescript
// frontend-web/src/app/layout.tsx
import * as Sentry from '@sentry/nextjs'
Sentry.init({ dsn: process.env.NEXT_PUBLIC_SENTRY_DSN, tracesSampleRate: 0.1 })
```

```python
# backend/app/main.py
import sentry_sdk
sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
```

#### 6.5 Alerting Rules (Grafana)

| Alert | Condition | Severity | Channel |
|---|---|---|---|
| API Error Rate High | error_rate > 1% for 5m | P2 | Slack + PagerDuty |
| Pipeline Failed | pipeline status = failed | P2 | Slack |
| Queue Backup | queue_depth > 100 for 10m | P2 | Slack |
| DB Connection Exhaustion | pool_usage > 80% for 5m | P1 | PagerDuty |
| Claude Token Budget 80% | daily tokens > 80% of budget | P3 | Slack |

**Deliverable**: Application running in staging with full monitoring. Load test shows P95 latency < 200ms at 500 concurrent users. No HIGH/CRITICAL vulnerabilities in security scan.

---

## Phase 7: Admin Panel & Performance Tracking (Weeks 19–20)

### Goal
Admin visibility into system health. Recommendation performance tracking (P&L).

### Tasks

#### 7.1 Admin API

- `GET /admin/users` — user list with settings summary
- `GET /admin/system/health` — system health with all service statuses
- `POST /admin/analysis/trigger` — trigger analysis for any user
- `GET /admin/pipelines` — recent pipeline runs + logs
- `GET /admin/claude/usage` — token usage and cost breakdown

#### 7.2 Admin Web Panel

Simple but functional admin section at `/admin/*` (protected by role check):
- User management table (search, filter, view settings)
- System health dashboard (green/red status per service)
- Pipeline log viewer (searchable, filterable by status)
- Manual trigger form (user select + exchange select)

#### 7.3 Recommendation Performance Tracking

Daily Celery task (`performance_tracker.py`) that:
1. Fetches all recommendations from 1W, 1M, 3M ago
2. Fetches current price for each ticker
3. Computes return % vs. entry price
4. Writes to `recommendation_performance` table
5. Updates the performance view on the dashboard

```python
@shared_task(name="app.tasks.performance_tracker.update_performance")
def update_performance():
    horizons = {"1w": 7, "1m": 30, "3m": 90}
    for horizon, days in horizons.items():
        target_date = date.today() - timedelta(days=days)
        recs = get_recommendations_for_date(target_date)
        for rec in recs:
            current_price = market_data_service.get_current_price(rec.ticker)
            return_pct = (current_price - rec.current_price) / rec.current_price * 100
            upsert_performance(rec.rec_id, horizon, current_price, return_pct)
```

Schedule: `0 18 * * 1-5` (6 PM weekdays — after markets close).

**Deliverable**: Admin can log in at `/admin`, see all users, trigger manual runs, view system health. Performance page shows accurate P&L data for past recommendations.

---

## Testing Strategy

### Unit Tests

**Backend** (pytest + pytest-asyncio):
- All service functions with mocked external APIs
- JWT generation/validation
- Pydantic schema validation
- Agent tool executor (mock Claude API)
- Celery task logic

**Frontend Web** (Vitest + React Testing Library):
- All custom hooks (mock TanStack Query)
- `RecommendationCard` renders for all action/risk combinations
- Form validation (settings, login, register)
- API client error handling

### Integration Tests

**Backend**:
- `POST /auth/login` → returns JWT → `GET /recommendations` → returns data
- Full pipeline run with mock Claude responses (via `httpx-mock`)
- Celery task scheduling and execution

### End-to-End Tests

**Web** (Playwright):
- Register → verify email → login → see dashboard
- Change schedule → verify Celery Beat schedule updated
- Subscribe to web push → trigger manual analysis → push notification received in browser

**Mobile** (Detox):
- Login → dashboard → notification tap → detail screen

---

## Environment Variables Reference

```bash
# .env.example

# Application
SECRET_KEY=                   # 64-byte random hex (openssl rand -hex 64)
DEBUG=false
ALLOWED_ORIGINS=https://marketanalyser.com

# JWT (RS256)
JWT_PRIVATE_KEY=              # RSA private key (PEM format, base64 encoded)
JWT_PUBLIC_KEY=               # RSA public key (PEM format, base64 encoded)

# Database
DATABASE_URL=postgresql+asyncpg://marketanalyser:PASSWORD@postgres:5432/marketanalyser
REDIS_URL=redis://:PASSWORD@redis:6379/0
MONGODB_URL=mongodb://marketanalyser:PASSWORD@mongodb:27017/marketanalyser?authSource=admin

# AI
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-opus-4-8
DAILY_TOKEN_BUDGET=10000000

# Market Data
ALPHA_VANTAGE_API_KEY=
POLYGON_API_KEY=
NEWS_API_KEY=

# Notifications
SENDGRID_API_KEY=
SENDGRID_FROM_EMAIL=noreply@marketanalyser.com
SENDGRID_FROM_NAME=Market Analyser
FIREBASE_CREDENTIALS=         # Path to service account JSON or inline JSON
VAPID_PRIVATE_KEY=            # Generated by: python -c "from pywebpush import Vapid; Vapid().generate_keys()"
VAPID_PUBLIC_KEY=
VAPID_CLAIM_EMAIL=admin@marketanalyser.com

# OAuth2
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
APPLE_CLIENT_ID=
APPLE_TEAM_ID=
APPLE_KEY_ID=
APPLE_PRIVATE_KEY=

# Monitoring
SENTRY_DSN=
GRAFANA_PASSWORD=

# Celery
CELERY_BROKER_URL=${REDIS_URL}
CELERY_RESULT_BACKEND=${REDIS_URL}
```

---

## Definition of Done (Per Phase)

A phase is complete when:
1. All listed tasks are implemented
2. Unit tests pass with ≥ 80% coverage
3. Integration tests pass
4. CI pipeline is green on main branch
5. API documentation is up-to-date (auto-generated from code)
6. No HIGH/CRITICAL security issues from automated scan
7. Performance: P95 latency < 200ms on affected endpoints
8. Feature demonstrated working end-to-end in a dev environment walkthrough
