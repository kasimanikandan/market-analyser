# Requirements Document — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Date**: 2026-06-18  
**Status**: Approved for Implementation

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Stakeholders & User Roles](#2-stakeholders--user-roles)
3. [Functional Requirements](#3-functional-requirements)
4. [Non-Functional Requirements](#4-non-functional-requirements)
5. [AI Agent Requirements](#5-ai-agent-requirements)
6. [Data Requirements](#6-data-requirements)
7. [Notification Requirements](#7-notification-requirements)
8. [Integration Requirements](#8-integration-requirements)
9. [Compliance & Regulatory](#9-compliance--regulatory)
10. [Acceptance Criteria](#10-acceptance-criteria)

---

## 1. Executive Summary

The AI Agent-Based Autonomous Share Market Analyzer is a full-stack application that autonomously runs a multi-agent AI pipeline every morning to analyze stock markets across configurable countries/exchanges. It synthesizes technical analysis, fundamental analysis, and market sentiment into ranked Top 10 share recommendations, then delivers those recommendations via email and push notifications (mobile + web) to subscribed users.

**Primary Value Proposition**: Zero-effort daily market intelligence delivered proactively to users with AI-grade analysis depth.

---

## 2. Stakeholders & User Roles

### 2.1 User Roles

| Role | Description | Permissions |
|---|---|---|
| `admin` | System administrator | Full system access, user management, global settings |
| `user` | Registered end-user | Personal settings, view recommendations, manage notifications |
| `service` | Internal service accounts | Background job execution, API-to-API calls |

### 2.2 User Personas

**Primary Persona: Retail Investor (Mani)**
- Checks market updates in the morning before work
- Wants actionable recommendations, not raw data dumps
- Uses both mobile (commute) and web (office)
- Non-expert in technical analysis

**Secondary Persona: Active Trader (Priya)**
- Wants detailed technical indicators
- Needs multiple market coverage
- Wants confidence scores and risk ratings
- Power user who customizes schedules and thresholds

---

## 3. Functional Requirements

### 3.1 User Authentication & Account Management

**REQ-AUTH-001**: Users shall register with email and password, or via OAuth2 (Google, Apple).

**REQ-AUTH-002**: System shall enforce email verification before granting full access.

**REQ-AUTH-003**: Users shall be able to reset passwords via email OTP (6-digit, 10-minute expiry).

**REQ-AUTH-004**: System shall support JWT-based authentication with RS256 signing and 15-minute access token + 7-day refresh token rotation.

**REQ-AUTH-005**: Users shall be able to manage up to 5 concurrent active sessions across devices.

**REQ-AUTH-006**: System shall enforce account lockout after 5 consecutive failed login attempts (15-minute lockout with exponential backoff).

**REQ-AUTH-007**: Multi-Factor Authentication (TOTP/FIDO2) shall be available as an optional user setting.

### 3.2 User Settings & Personalization

**REQ-SETTINGS-001**: Users shall configure which market(s) to analyze (multi-select from supported exchanges).

**REQ-SETTINGS-002**: Users shall configure the daily analysis time (default 08:00 AM, resolution: 15 minutes, timezone-aware).

**REQ-SETTINGS-003**: Users shall configure notification channels per-event: email on/off, mobile push on/off, web push on/off.

**REQ-SETTINGS-004**: Users shall configure minimum confidence threshold for recommendations to appear (0–100%, default 60%).

**REQ-SETTINGS-005**: Users shall configure risk tolerance level (Conservative / Moderate / Aggressive).

**REQ-SETTINGS-006**: Users shall configure portfolio context (optional) — current holdings that affect recommendation weighting.

**REQ-SETTINGS-007**: Users shall pause/resume the daily analysis schedule without deleting their account.

### 3.3 Supported Markets

**REQ-MARKET-001**: System shall support the following markets at launch (Phase 1):

| Country | Exchanges |
|---|---|
| United States | NYSE, NASDAQ, AMEX |
| India | NSE, BSE |
| United Kingdom | LSE, AIM |
| Germany | XETRA, Frankfurt |
| Japan | TSE (Tokyo) |
| Australia | ASX |
| Canada | TSX, TSXV |
| Singapore | SGX |

**REQ-MARKET-002**: Admin shall be able to add new exchanges without code deployment (configuration-driven).

**REQ-MARKET-003**: System shall handle market holidays gracefully — skip analysis on exchange holidays, notify user.

**REQ-MARKET-004**: System shall apply exchange-appropriate trading hours when scheduling intraday data collection.

### 3.4 AI-Driven Market Analysis

**REQ-ANALYSIS-001**: Every day at the user's configured time, the system shall automatically trigger a complete market analysis pipeline.

**REQ-ANALYSIS-002**: The analysis pipeline shall be executed by a coordinated multi-agent AI system (see Section 5).

**REQ-ANALYSIS-003**: The analysis shall cover:
- All actively listed stocks on the configured exchange(s)
- Pre-screening to focus agents on top-scoring candidates (top 20% by composite score)
- Full deep analysis on the pre-screened candidate set

**REQ-ANALYSIS-004**: The analysis shall incorporate:
- **Technical Analysis**: RSI, MACD, Bollinger Bands, EMA(20/50/200), Volume trends, Support/Resistance levels, Chart patterns (Head & Shoulders, Double Top/Bottom, Triangles)
- **Fundamental Analysis**: P/E ratio, P/B ratio, EPS growth, Revenue growth, Debt-to-Equity, Return on Equity (ROE), Free Cash Flow yield
- **Sentiment Analysis**: News sentiment (last 48 hours), Social media sentiment (Reddit, Twitter/X), Analyst rating changes, Insider trading signals
- **Market Context**: Macro-economic indicators, Sector rotation signals, Market breadth (Advance/Decline ratio), VIX / fear index

**REQ-ANALYSIS-005**: Analysis shall produce a ranked list of Top 10 recommendations with:
- Stock ticker and name
- Current price and price targets (1-week, 1-month, 3-month)
- Confidence score (0–100%)
- Risk rating (Low / Medium / High)
- Primary reason for recommendation (max 3 key factors)
- Supporting evidence summary (2–4 sentences)
- Suggested action (Buy / Hold / Watch)
- Stop-loss suggestion
- Position sizing guidance (% of portfolio)

**REQ-ANALYSIS-006**: System shall track historical recommendation performance — track each recommendation's P&L against the suggested entry price over 1W, 1M, 3M horizons.

**REQ-ANALYSIS-007**: System shall complete the full analysis pipeline within 20 minutes of the scheduled time (SLA).

**REQ-ANALYSIS-008**: If the pipeline fails or times out, the system shall retry up to 3 times with exponential backoff, and notify the admin on final failure.

### 3.5 Recommendations Dashboard

**REQ-DASH-001**: Users shall see today's Top 10 recommendations on their dashboard immediately after login.

**REQ-DASH-002**: Each recommendation card shall display: ticker, company name, sector, current price, confidence score, risk level, action (Buy/Hold/Watch), and a brief rationale.

**REQ-DASH-003**: Users shall be able to expand a recommendation to see full analysis details.

**REQ-DASH-004**: Users shall be able to browse historical recommendations by date.

**REQ-DASH-005**: Users shall see performance tracking: how past recommendations performed over 1W, 1M, 3M.

**REQ-DASH-006**: Dashboard shall display real-time market indices for the user's configured markets.

**REQ-DASH-007**: Users shall be able to filter/sort recommendations by confidence, risk, sector, and action type.

**REQ-DASH-008**: Dashboard shall show a live "Analysis in Progress" status when the daily pipeline is running.

### 3.6 Notifications

Covered in detail in Section 7.

### 3.7 Admin Panel

**REQ-ADMIN-001**: Admin shall view all registered users, their settings, and analysis status.

**REQ-ADMIN-002**: Admin shall manually trigger an analysis run for any user or globally.

**REQ-ADMIN-003**: Admin shall view pipeline execution logs and error reports.

**REQ-ADMIN-004**: Admin shall configure global settings: API key rotation, rate limits, supported exchanges.

**REQ-ADMIN-005**: Admin shall view system health metrics: API latency, queue depth, DB pool usage, AI token consumption.

---

## 4. Non-Functional Requirements

### 4.1 Performance

**REQ-PERF-001**: API response time (P95) shall be ≤ 200ms for read endpoints and ≤ 500ms for write endpoints under normal load.

**REQ-PERF-002**: Web app initial page load (Largest Contentful Paint) shall be ≤ 2.5 seconds on a 4G connection.

**REQ-PERF-003**: Mobile app cold start shall be ≤ 3 seconds on a mid-range device (Pixel 6 equivalent).

**REQ-PERF-004**: The system shall support 10,000 concurrent users without degradation.

**REQ-PERF-005**: Analysis pipeline throughput: System shall be able to run analysis for 1,000 users simultaneously using distributed Celery workers.

**REQ-PERF-006**: Real-time WebSocket connections shall support 5,000 concurrent subscribers per node.

### 4.2 Scalability

**REQ-SCALE-001**: The backend shall be horizontally scalable — adding nodes shall linearly increase throughput.

**REQ-SCALE-002**: AI agent workers shall auto-scale based on queue depth (Kubernetes HPA or ECS auto-scaling).

**REQ-SCALE-003**: Database connections shall be managed via connection pooling (PgBouncer for PostgreSQL, max pool of 200 per node).

### 4.3 Availability & Reliability

**REQ-AVAIL-001**: System uptime SLA: 99.5% monthly (excluding planned maintenance).

**REQ-AVAIL-002**: No single point of failure: all critical services (API, DB, Cache) shall run with at least 2 replicas.

**REQ-AVAIL-003**: Database shall have automated daily backups with 30-day retention and point-in-time recovery to within 1 hour.

**REQ-AVAIL-004**: Failed analysis jobs shall be retried automatically without user intervention.

### 4.4 Security

See [SECURITY.md](SECURITY.md) for the complete security requirements. Summary:

**REQ-SEC-001**: All data in transit shall be encrypted using TLS 1.3.

**REQ-SEC-002**: All sensitive data at rest shall be encrypted (AES-256).

**REQ-SEC-003**: API keys and secrets shall never be stored in source code; use environment variables or a secrets manager (AWS Secrets Manager / HashiCorp Vault).

**REQ-SEC-004**: All user inputs shall be sanitized and validated before processing.

**REQ-SEC-005**: OWASP Top 10 vulnerabilities shall be mitigated by design.

**REQ-SEC-006**: Rate limiting shall be applied per-IP and per-user on all endpoints.

**REQ-SEC-007**: All authentication events shall be audit-logged.

### 4.5 Maintainability

**REQ-MAINT-001**: Code coverage (unit + integration tests) shall be ≥ 80%.

**REQ-MAINT-002**: Every API endpoint shall have OpenAPI 3.1 documentation auto-generated from code.

**REQ-MAINT-003**: All services shall expose `/health` and `/ready` endpoints for monitoring.

**REQ-MAINT-004**: Structured JSON logging shall be used throughout the backend (with correlation IDs).

**REQ-MAINT-005**: Deployments shall be zero-downtime rolling deployments.

### 4.6 Observability

**REQ-OBS-001**: Application metrics shall be exported in Prometheus format.

**REQ-OBS-002**: Distributed tracing shall be implemented using OpenTelemetry (traces sent to Jaeger/Grafana Tempo).

**REQ-OBS-003**: Error tracking shall use Sentry with source maps for both frontend apps.

**REQ-OBS-004**: Alerts shall be configured for: API error rate > 1%, queue depth > 500, DB connections > 80% pool capacity, analysis pipeline timeout.

---

## 5. AI Agent Requirements

### 5.1 Agent Architecture

**REQ-AI-001**: The system shall use a multi-agent architecture where each agent specializes in a distinct analysis domain. Agents shall be coordinated by a master Orchestrator.

**REQ-AI-002**: All agents shall use Claude claude-opus-4-8 (Anthropic) with `thinking: {type: "adaptive"}` for complex reasoning tasks.

**REQ-AI-003**: Agents shall use structured tool use (function calling) to interact with external data sources and internal services.

### 5.2 Individual Agents

**REQ-AI-AGENT-001: Market Data Collection Agent**
- Tool use to call Alpha Vantage, Yahoo Finance, Polygon.io APIs
- Collect OHLCV data, company metadata, sector classification
- Return normalized data structures for downstream agents

**REQ-AI-AGENT-002: Technical Analysis Agent**
- Compute all technical indicators using pandas-ta / TA-Lib
- Use AI to interpret indicator confluence and pattern recognition
- Score each security 0–100 on technical signal strength

**REQ-AI-AGENT-003: Fundamental Analysis Agent**
- Collect latest financial statements (income, balance sheet, cash flow)
- Compute valuation ratios, growth metrics, quality scores
- Score each security 0–100 on fundamental strength

**REQ-AI-AGENT-004: Sentiment Analysis Agent**
- Collect news articles from NewsAPI, Google News RSS
- Analyze social sentiment from Reddit (financial subreddits) and Twitter
- Aggregate analyst rating changes from Refinitiv/Bloomberg data
- Return sentiment score (-100 to +100) per security

**REQ-AI-AGENT-005: Macro Context Agent**
- Fetch macro indicators: CPI, GDP, interest rates, currency movements
- Assess sector rotation signals
- Output macro risk score affecting overall confidence

**REQ-AI-AGENT-006: Recommendation Engine Agent**
- Combine outputs from agents 001–005 using weighted scoring
- Apply user's risk tolerance and portfolio context
- Rank and select Top 10 with full rationale
- Generate price targets and stop-loss levels

**REQ-AI-AGENT-007: Report Generation Agent**
- Generate human-readable report from structured recommendation data
- Adapt language to user's expertise level (Beginner / Intermediate / Advanced)
- Format for email HTML, push notification summary, and JSON API response

**REQ-AI-AGENT-008: Notification Dispatch Agent**
- Trigger email via SendGrid
- Trigger FCM push notification (mobile)
- Trigger Web Push notification (web)
- Record notification delivery status

### 5.3 Agent Quality Requirements

**REQ-AI-QUAL-001**: Each agent's tool calls shall be validated — invalid inputs shall be caught and logged before Claude processes them.

**REQ-AI-QUAL-002**: Agent outputs shall be validated against Pydantic schemas before passing to downstream agents.

**REQ-AI-QUAL-003**: The Orchestrator shall maintain a structured state object throughout the pipeline — enabling audit trails and partial-failure recovery.

**REQ-AI-QUAL-004**: Total Claude API token usage per full pipeline run shall be monitored and budgeted to control costs.

---

## 6. Data Requirements

### 6.1 Market Data

**REQ-DATA-001**: System shall collect and store the following market data types:
- Daily OHLCV (Open, High, Low, Close, Volume) — minimum 5 years history
- 5-minute intraday OHLCV — rolling 90-day window
- Company fundamentals (quarterly, annually) — minimum 5 years
- Dividend history
- Corporate actions (splits, mergers)
- Analyst ratings history

**REQ-DATA-002**: Market data shall be sourced from at least 2 independent providers for cross-validation.

**REQ-DATA-003**: Data quality checks shall reject or flag outlier data points (price spikes > 3 standard deviations).

### 6.2 User Data

**REQ-DATA-004**: User PII (name, email) shall be stored encrypted in PostgreSQL.

**REQ-DATA-005**: User preferences and settings shall be stored in PostgreSQL in a versioned table (audit history).

**REQ-DATA-006**: User data export (GDPR Article 20) shall be supported — export all user data as JSON on request.

**REQ-DATA-007**: User account deletion (GDPR Article 17) shall be supported — purge all PII within 30 days.

### 6.3 Analysis & Recommendation Data

**REQ-DATA-008**: Every analysis run result shall be stored in MongoDB with full agent outputs and metadata.

**REQ-DATA-009**: Recommendations shall be stored in PostgreSQL with immutable records (no update/delete of historical recs).

**REQ-DATA-010**: Analysis run status and logs shall be stored in PostgreSQL for auditability.

---

## 7. Notification Requirements

### 7.1 Email Notifications

**REQ-NOTIF-EMAIL-001**: Daily analysis email shall be sent within 5 minutes of analysis pipeline completion.

**REQ-NOTIF-EMAIL-002**: Email shall include:
- Summary header with market index performance
- Top 10 recommendations in a formatted HTML table with color-coded risk levels
- Brief AI rationale for each recommendation
- Performance of last week's recommendations vs. actuals
- Unsubscribe link (CAN-SPAM / GDPR compliant)

**REQ-NOTIF-EMAIL-003**: Email shall be mobile-responsive HTML with a plain-text fallback.

**REQ-NOTIF-EMAIL-004**: Failed email deliveries shall be retried up to 3 times over 30 minutes; failures logged and admin alerted after exhaustion.

**REQ-NOTIF-EMAIL-005**: Emails shall be sent from a verified domain with SPF, DKIM, and DMARC configured.

### 7.2 Mobile Push Notifications (FCM)

**REQ-NOTIF-PUSH-001**: Mobile push notification shall be sent to all registered devices of the user within 5 minutes of analysis completion.

**REQ-NOTIF-PUSH-002**: Push notification payload:
- Title: "Your Morning Market Brief is Ready"
- Body: "#1 Pick: [TICKER] — [Confidence]% confident, [Action]"
- Data payload: `analysis_id`, `date`, `market` (for deep link routing)

**REQ-NOTIF-PUSH-003**: Users shall be able to configure push notification sound and badge behavior.

**REQ-NOTIF-PUSH-004**: Device tokens shall be refreshed automatically on FCM token rotation events.

### 7.3 Web Push Notifications

**REQ-NOTIF-WEBPUSH-001**: Web push notifications shall use the Web Push Protocol (VAPID keys).

**REQ-NOTIF-WEBPUSH-002**: Clicking a web push notification shall navigate the user to the specific analysis in the web app.

**REQ-NOTIF-WEBPUSH-003**: Web push shall work when the browser tab is closed (service worker based).

### 7.4 In-App Real-Time Updates

**REQ-NOTIF-WS-001**: While the analysis pipeline is running, the web app dashboard shall show live progress updates via WebSocket.

**REQ-NOTIF-WS-002**: WebSocket events shall include: `analysis.started`, `analysis.agent_complete`, `analysis.complete`, `analysis.failed`.

---

## 8. Integration Requirements

### 8.1 Market Data APIs

| Provider | Purpose | Auth |
|---|---|---|
| Alpha Vantage | Stock OHLCV, fundamentals, news sentiment | API Key |
| Yahoo Finance (yfinance) | OHLCV, ratios, options data | No auth (public) |
| Polygon.io | Real-time + historical data, market status | API Key |
| NewsAPI | Financial news articles | API Key |
| Reddit API | Social sentiment (wallstreetbets, investing, etc.) | OAuth2 |

**REQ-INT-001**: All external API calls shall have configurable timeouts (default 30s) and circuit breakers.

**REQ-INT-002**: API responses shall be cached in Redis: market data cache TTL = 15 minutes, news cache TTL = 60 minutes.

**REQ-INT-003**: Rate limit budgets for each external API shall be monitored; warnings triggered at 80% usage.

### 8.2 AI Service

**REQ-INT-AI-001**: Anthropic Claude API calls shall use the official `anthropic` Python SDK.

**REQ-INT-AI-002**: All Claude API calls shall use streaming for responses with `max_tokens` > 2000.

**REQ-INT-AI-003**: Claude API usage (input tokens, output tokens, cost estimate) shall be tracked per pipeline run.

**REQ-INT-AI-004**: Claude API keys shall be rotated from environment/secrets manager; never hardcoded.

### 8.3 Notification Services

**REQ-INT-NOTIF-001**: Email via SendGrid API (primary) with AWS SES as fallback.

**REQ-INT-NOTIF-002**: Mobile push via Firebase Admin SDK (server-side FCM v1 API).

**REQ-INT-NOTIF-003**: Web push via `pywebpush` library with VAPID authentication.

### 8.4 Authentication Providers (OAuth2)

**REQ-INT-AUTH-001**: Google OAuth2 (web and mobile via Expo AuthSession).

**REQ-INT-AUTH-002**: Apple Sign In (mobile via Expo + web via Sign in with Apple JS).

---

## 9. Compliance & Regulatory

**REQ-COMP-001**: The application is an informational tool only — all recommendations must carry a clear disclaimer that they are AI-generated suggestions, not financial advice, and users must accept Terms of Service confirming they understand this.

**REQ-COMP-002**: GDPR compliance (EU users): right to access, right to erasure, data export, consent management, privacy policy.

**REQ-COMP-003**: CAN-SPAM compliance (US email): unsubscribe link in every marketing email, sender identification, physical address in footer.

**REQ-COMP-004**: Data residency: User data storage region shall be configurable to support GDPR EU data residency requirements.

**REQ-COMP-005**: Financial disclaimer shall appear on every recommendation screen and in every notification.

---

## 10. Acceptance Criteria

### 10.1 Core Flow (Happy Path)

```
GIVEN a registered user with email notifications enabled, India (NSE) market selected, and 08:00 IST schedule
WHEN the clock reaches 08:00 IST on a trading day
THEN:
  1. A Celery task fires within 1 minute of 08:00 IST
  2. The multi-agent pipeline completes within 20 minutes
  3. Top 10 NSE recommendations are stored in the database
  4. An HTML email is delivered to the user's inbox within 5 minutes of pipeline completion
  5. A mobile push notification arrives on the user's registered device within 5 minutes of pipeline completion
  6. The web dashboard shows the new recommendations when refreshed
  7. The WebSocket event `analysis.complete` is broadcast to any active web sessions
```

### 10.2 Failure Recovery

```
GIVEN the Alpha Vantage API is down
WHEN the Market Data Collection Agent attempts to fetch OHLCV data
THEN:
  1. The circuit breaker trips after 3 consecutive failures
  2. The agent falls back to Yahoo Finance as the secondary provider
  3. The pipeline completes with a reduced-confidence flag in the output
  4. Analysis results are delivered to the user with a "Data source degraded" notice
```

### 10.3 User Settings Change

```
GIVEN a user changes their analysis schedule from 08:00 to 09:30 AM
WHEN the change is saved
THEN:
  1. The old Celery beat schedule entry is removed
  2. A new Celery beat schedule entry is created for 09:30
  3. The change is effective from the next calendar day
  4. The user sees a confirmation toast with the next scheduled run time
```

### 10.4 Security

```
GIVEN an unauthenticated request to GET /api/v1/recommendations
WHEN the request arrives without an Authorization header
THEN:
  1. The server returns HTTP 401 Unauthorized
  2. No recommendation data is leaked
  3. The attempt is logged in the security audit trail
```
