# Technology Stack — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Date**: 2026-06-18

---

## Decision Summary

| Layer | Technology | Version | Why |
|---|---|---|---|
| AI Engine (default) | Anthropic Claude claude-opus-4-8 | Latest | Best-in-class reasoning, adaptive thinking for financial analysis |
| AI Engine (alt) | OpenAI, Google Gemini, Groq | — | User-selectable via settings; programmatic YFinance + JSON prompt |
| Backend Framework | Python FastAPI | 0.115 | Async-native, best AI/ML ecosystem, OpenAPI auto-docs |
| ORM | SQLAlchemy 2 (async) + Alembic | 2.x | Async-native, 4 migrations applied |
| Task Scheduler | Celery + RedBeat | 5.4 | Distributed workers, dynamic schedule management |
| Web Frontend | Next.js (App Router) | 14 | SSR + RSC reduces bundle size; great DX with TypeScript |
| Mobile Frontend | React Native + Expo | 0.74 / 51 | Code sharing with web, managed builds via EAS |
| Shared UI | shadcn/ui + Tailwind CSS | Latest | Accessible, composable, zero runtime overhead |
| Primary DB | PostgreSQL 16 + pgvector | 16 | ACID, relational integrity, vector extension for AI |
| Time-Series DB | TimescaleDB | 2.x | Market price data — auto-compression, continuous aggregates |
| Cache / Queue | Redis 7 | 7.2 | In-memory speed, Pub/Sub for WebSocket, Celery broker, rate limiting |
| Document Store | MongoDB 7 | 7.0 | Flexible schema for large AI analysis JSON documents |
| Auth | JWT RS256 | — | Ephemeral keypair in dev, Secret Manager in prod |
| Field Encryption | AES-256-GCM via Fernet | — | PII fields; HMAC blind_hash for indexed email lookup |
| RBAC | Role column on users table | — | admin / user roles, read from DB on every request |
| Rate Limiting | Redis fixed-window counter | — | Applied to all auth + state-changing endpoints |
| Email | SendGrid | API v3 | Verification, password reset OTP, analysis reports |
| Mobile Push | Firebase FCM v1 API | v1 | Per-device multicast via device_push_tokens table (ios/android/web) |
| Web Push | Web Push Protocol (VAPID) + pywebpush | — | Browser-native; `public/sw.js` service worker; useWebPush hook |
| Monitoring | Prometheus + Grafana | Latest | Self-hosted; backend /metrics; auto-provisioned Grafana datasource |
| Error Tracking | Sentry | Latest | Backend init in main.py; web sentry.client.config.ts + sentry.server.config.ts + withSentryConfig |
| Container | Docker + Docker Compose | 26 / 2.27 | Dev-prod parity, easy local setup |
| CI/CD | GitHub Actions | — | .github/workflows/ci.yml — backend pytest + frontend tsc |
| E2E Testing | Playwright | Latest | Web E2E test suite |

---

## 1. AI Engine

### Multi-Provider LLM Support

The platform supports four LLM providers, selectable per user in Settings → LLM Configuration. Each provider uses a different pipeline integration:

| Provider | Integration | Default Model |
|---|---|---|
| Anthropic (default) | MCP + tool_runner — agents declare tools, SDK handles the agentic loop | claude-opus-4-8 |
| OpenAI | Programmatic YFinance data fetch + structured JSON prompt | gpt-4o |
| Google Gemini | Programmatic YFinance data fetch + structured JSON prompt | gemini-1.5-pro |
| Groq | Programmatic YFinance data fetch + structured JSON prompt | llama-3.3-70b-versatile |

Users can also supply their own API key via Settings (stored encrypted at rest with AES-256-GCM). If no key is set, the server default key is used.

### Claude claude-opus-4-8 (Anthropic — default)

**Why Claude claude-opus-4-8 specifically**:
- Adaptive thinking (`thinking: {"type": "adaptive"}`) enables the model to engage deeper reasoning on complex market analysis without requiring a fixed budget — it allocates thinking tokens dynamically based on task complexity
- 1M token context window allows processing large market datasets within a single call
- Structured tool use (function calling) enables clean agent-tool separation — agents declare what they need, the SDK handles the loop
- Streaming support for long-running analysis calls prevents timeout issues
- Python SDK (`anthropic`) is first-class, well-documented, and async-native

---

## 2. Backend

### Python 3.12

Python is the natural choice for an AI/ML-heavy application:
- `anthropic` SDK, `pandas-ta`, `ta-lib`, `yfinance`, `numpy` — all first-class Python libraries
- FastAPI, Celery, SQLAlchemy — mature async ecosystem
- Type hints + Pydantic v2 provide runtime validation with static analysis support

**Alternative considered**: Node.js/TypeScript — rejected because the AI/ML library ecosystem (TA-Lib, pandas, yfinance) is Python-first; using Node.js would require wrapping Python microservices anyway.

### FastAPI 0.115

- Native `async/await` — critical for non-blocking IO in a high-throughput API
- Pydantic v2 integration for automatic request/response validation
- OpenAPI 3.1 documentation auto-generated from Python types
- Dependency injection system enables clean auth, DB session, and rate-limit middleware
- WebSocket support built-in

**Alternative considered**: Django REST Framework — rejected because Django's synchronous ORM and view model would require significant async workarounds for Celery integration and WebSocket support.

### Celery 5.4 + RedBeat

Celery handles:
1. **Per-user scheduled tasks**: Every user has their own Celery Beat entry at their configured time. RedBeat stores schedules in Redis (not a database file), enabling dynamic additions/removals at runtime without restarting the Beat scheduler.
2. **Distributed AI workers**: Multiple Celery workers can process analysis tasks in parallel (one task per worker because AI tasks are compute-intensive).
3. **Retry logic**: Built-in retry with exponential backoff for transient failures.
4. **Task monitoring**: Flower web UI for task introspection.

**Alternative considered**: APScheduler — rejected because it's in-process only; can't distribute tasks across multiple workers for scale. Celery Beat + RedBeat is the de-facto standard for distributed scheduling.

---

## 3. Web Frontend

### Next.js 14 (App Router)

- **Server Components**: Reduces client-side JavaScript. The recommendations list is rendered server-side on first load, improving LCP metrics.
- **Streaming**: Suspense boundaries + streaming allow the dashboard to render progressively while data loads.
- **Route Handlers**: API proxy routes in Next.js prevent CORS issues and allow token management server-side.
- **Image Optimization**: `next/image` optimizes chart images and market logos automatically.
- TypeScript 5 strict mode from the start.

### shadcn/ui + Tailwind CSS

shadcn/ui provides accessible, unstyled-by-default components that are copied into the project (not a runtime dependency). This means:
- Zero runtime overhead (no CSS-in-JS)
- Full customization — components live in `/components/ui/`
- Built on Radix UI primitives (accessible by default)
- Tailwind utilities for all styling

### TanStack Query v5

- Declarative data fetching with caching, background refetch, and optimistic updates
- Automatic cache invalidation after mutations
- `useInfiniteQuery` for paginated history
- Works with React Suspense for streaming UX

### Recharts / Tremor

- SVG-based charts (no Canvas — better accessibility and SSR compatibility)
- Tremor wraps Recharts with financial-dashboard-ready presets

---

## 4. Mobile Frontend

### React Native 0.74 + Expo SDK 51

**Why Expo (not bare React Native)**:
- Managed workflow for faster setup and consistent native module support
- EAS Build for cloud-hosted iOS/Android builds (no Mac required for Android CI)
- Expo Router for file-based navigation (mirrors Next.js App Router — shared mental model)
- Expo Notifications unified API for FCM + APNs

### NativeWind 4

Tailwind CSS classes mapped to React Native StyleSheet — same utility classes as web, maintaining design consistency across platforms. The class names are identical to web Tailwind, reducing the cognitive load of context-switching.

### Shared Code (`packages/shared`)

A monorepo workspace package containing:
- TypeScript types for API responses (`types/api.ts`)
- Zod schemas for validation (identical on web and mobile)
- API client factory (`lib/apiClient.ts`) — configured with the appropriate base URL per platform
- Business logic utilities (formatting, calculations)

---

## 5. Data Layer

### PostgreSQL 16

Primary OLTP database for all structured, relational data:

- **pgvector extension**: Stores AI embedding vectors (for future semantic search of recommendations)
- **TimescaleDB extension**: Added to the same PostgreSQL instance for time-series market data (avoids running a separate database cluster)
- **Row-Level Security (RLS)**: Users can only access their own recommendations/settings at the database level — defense in depth
- **Partitioning**: `recommendations` table partitioned by `analysis_date` for efficient historical queries

### TimescaleDB

TimescaleDB is a PostgreSQL extension — not a separate database. It adds:
- **Hypertables**: Auto-partition `market_prices` by time and symbol
- **Continuous aggregates**: Pre-computed daily/weekly OHLCV rollups — dashboard queries hit aggregates, not raw data
- **Compression**: Columnar compression on historical data (> 7 days) reduces storage 80-95%
- **Retention policies**: Auto-drop raw 5-min data > 90 days

**Alternative considered**: InfluxDB 3.0 — rejected to avoid operating an additional database cluster; TimescaleDB runs on PostgreSQL, sharing the same HA setup, backups, and connection pool.

### Redis 7

Single-node for development, 3-node Sentinel/Cluster for production.

Uses:
1. Celery broker + result backend (queues AI tasks)
2. RedBeat dynamic schedule storage
3. HTTP response cache (market data: 15 min TTL)
4. Rate limiting counters (sliding window per IP + user)
5. WebSocket Pub/Sub channel (broadcast pipeline events)
6. Session metadata cache (fast token validation)

### MongoDB 7

Stores documents that have flexible, nested structure:
- Full AI agent output (large JSON with nested arrays of indicators, news articles, reasoning chains)
- Raw news articles (varying schema by source)
- Reddit/Twitter sentiment snapshots

**Why not PostgreSQL JSONB?** The documents can exceed 1MB and have deeply nested arrays. PostgreSQL JSONB is good for structured JSON with a known schema; MongoDB is better for truly schemaless, large documents where field-level querying is needed (e.g., `recommendations.technical_analysis.patterns.name`).

---

## 6. Authentication

### JWT RS256 + Refresh Token Rotation

- **RS256 (asymmetric)**: Private key signs tokens on the backend; public key can be distributed to services for verification without secret sharing.
- **Short-lived access token** (15 min): Limits the window for stolen-token misuse.
- **Refresh token rotation** (7-day sliding): New refresh token issued on each use; old one immediately invalidated.
- **httpOnly cookie** (web): Prevents JavaScript access to tokens.
- **Expo SecureStore** (mobile): Encrypted keychain storage.

### OAuth2 (Google + Apple)

- Reduces friction for new users (no password to remember)
- Google OIDC on web (Authorization Code + PKCE flow)
- Apple Sign In on mobile (required by App Store guidelines for apps that offer social login)
- Server-side token exchange — the frontend only sees our JWT, never the Google/Apple token

---

## 7. Notifications

### SendGrid (Email)

- **SMTP-free API**: More reliable than raw SMTP, with delivery analytics
- **Dynamic templates**: HTML email templates managed in SendGrid dashboard, parameterized via API
- **Suppression management**: Unsubscribe/bounce lists managed automatically
- **SPF/DKIM/DMARC**: Configured on the sending domain to prevent spam classification
- **Fallback**: AWS SES as secondary sender if SendGrid is degraded

### Firebase Cloud Messaging (Mobile Push)

- Single SDK covers both Android (FCM) and iOS (APNs bridge)
- FCM v1 API (HTTP/2) — the legacy FCM API is deprecated in June 2024
- Firebase Admin SDK (Python) for server-side sends
- **Per-device multicast**: device tokens stored in `device_push_tokens` table (not topic-based). Each user may have multiple tokens (multiple devices, platforms: ios/android/web).
- `POST /notifications/device-token` upserts with UNIQUE(user_id, fcm_token) — safe to call on every app launch
- `DELETE /notifications/device-token` removes a specific token on logout or permission revocation
- Deep link on notification tap navigates to `/run/${run_id}` in the mobile app

### Web Push (VAPID)

- Vendor-free: no Firebase required for browser push
- Service Worker (`public/sw.js`) intercepts push events when tab is closed
- Click action navigates to specific analysis run in the web app
- `pywebpush` library handles VAPID authentication server-side
- VAPID public key exposed at `GET /notifications/vapid-key` for browser subscription setup
- `useWebPush` hook in `frontend-web/src/hooks/useWebPush.ts` handles subscription lifecycle
- Web Push subscriptions stored in `web_push_subscriptions` table

---

## 8. Infrastructure & DevOps

### Docker + Docker Compose

All services containerized. Multi-stage Dockerfiles:
1. Stage 1 (`builder`): Installs dependencies, runs linting/tests
2. Stage 2 (`runtime`): Minimal image with only production artifacts

Result: production images are < 200 MB.

### GitHub Actions

Implemented workflow:
- `.github/workflows/ci.yml`: Runs on all PRs — backend `pytest backend/tests/` + frontend `tsc`. Triggers on push and pull_request.

### Prometheus + Grafana (Monitoring)

Separate compose file `docker-compose.monitoring.yml` — started alongside the main stack:

```bash
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d
```

- **Prometheus** (port 9090): scrapes `backend:8000/metrics` per `infra/prometheus/prometheus.yml`
- **Grafana** (port 3001): auto-provisioned with Prometheus datasource via `infra/grafana/provisioning/datasources/prometheus.yml`
- Backend metrics tracked: API request counts/latency, pipeline run counts/duration, LLM token usage, Celery queue depth

### Playwright (E2E Testing)

Playwright is used for end-to-end testing of the web frontend:

```bash
cd frontend-web && pnpm exec playwright test
```

Key E2E flows tested:
- Register → verify email → login → dashboard
- Change schedule → verify effect
- Subscribe to web push → trigger analysis → receive notification

### Nginx

- TLS termination (Let's Encrypt / ACME)
- Upstream: FastAPI (ASGI), Next.js (Node.js)
- WebSocket upgrade headers (`Upgrade`, `Connection`)
- HTTP/2 enabled
- Gzip compression for text responses
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`

---

## 9. Market Data Sources

| Provider | Data | Tier | Cost |
|---|---|---|---|
| Alpha Vantage | OHLCV, fundamentals, EPS, news sentiment | Premium | ~$50/mo |
| Yahoo Finance (`yfinance`) | OHLCV, ratios, options chain | Free (scraping) | $0 |
| Polygon.io | Real-time quotes, market status, aggregates | Starter | $29/mo |
| NewsAPI | Financial news articles | Developer | $449/mo (or free dev tier) |
| Reddit API | Posts from r/wallstreetbets, r/investing | Free | $0 |
| FRED (Federal Reserve) | Macro indicators (CPI, GDP, Fed rates) | Free | $0 |

**Fallback strategy**: Primary = Alpha Vantage + Polygon. If either fails (circuit breaker open), fall back to `yfinance`. Analysis completes with a data quality warning in the report.

---

## 10. Version & Dependency Policy

- **Python packages**: Pinned in `requirements.txt` with exact versions. `pip-tools` manages the lock file.
- **Node.js packages**: `package.json` uses caret ranges; `pnpm-lock.yaml` locks exact versions.
- **Database versions**: Docker images use specific version tags (e.g., `postgres:16.3`), never `latest`.
- **Base Docker images**: Distroless or Alpine-based for minimal attack surface.
- **Dependency auditing**: `pip-audit` (Python) and `pnpm audit` (Node.js) run in CI on every PR.
- **Renovate Bot**: Automated PRs for dependency updates, with CI passing before merge.
