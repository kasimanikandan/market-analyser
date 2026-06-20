# Database Schema — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Date**: 2026-06-18

---

## 1. PostgreSQL Schema (Primary OLTP)

All tables in schema `public`. TimescaleDB hypertables in schema `timeseries`.

### 1.1 Users & Authentication

```sql
-- ── users ──────────────────────────────────────────────────────────
CREATE TABLE users (
    user_id         TEXT PRIMARY KEY DEFAULT ('usr_' || gen_ulid()),
    email           BYTEA NOT NULL UNIQUE,          -- AES-256-GCM encrypted
    email_hash      TEXT NOT NULL UNIQUE,            -- HMAC-SHA256 for lookup
    full_name       BYTEA,                           -- AES-256-GCM encrypted
    password_hash   TEXT,                            -- bcrypt, NULL for OAuth users
    role            TEXT NOT NULL DEFAULT 'user'
                    CHECK (role IN ('admin', 'user', 'service')),
    email_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    mfa_enabled     BOOLEAN NOT NULL DEFAULT FALSE,
    mfa_secret      BYTEA,                           -- encrypted TOTP secret
    deletion_requested_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_email_hash ON users (email_hash);
CREATE INDEX idx_users_role ON users (role);

-- Row-Level Security
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
CREATE POLICY users_self_access ON users
    USING (user_id = current_setting('app.current_user_id', TRUE));
CREATE POLICY users_admin_access ON users
    USING (current_setting('app.current_user_role', TRUE) = 'admin');
```

```sql
-- ── oauth_connections ───────────────────────────────────────────────
CREATE TABLE oauth_connections (
    id              TEXT PRIMARY KEY DEFAULT ('oauth_' || gen_ulid()),
    user_id         TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    provider        TEXT NOT NULL CHECK (provider IN ('google', 'apple')),
    provider_user_id TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider, provider_user_id)
);

CREATE INDEX idx_oauth_user ON oauth_connections (user_id);
```

```sql
-- ── refresh_tokens ──────────────────────────────────────────────────
CREATE TABLE refresh_tokens (
    id              TEXT PRIMARY KEY DEFAULT ('rtk_' || gen_ulid()),
    user_id         TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    token_hash      TEXT NOT NULL UNIQUE,           -- SHA-256 of the raw token
    device_name     TEXT,
    device_platform TEXT,                           -- 'web', 'ios', 'android'
    ip_address      INET,
    user_agent      TEXT,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens (user_id);
CREATE INDEX idx_refresh_tokens_hash ON refresh_tokens (token_hash);
```

```sql
-- ── account_lockouts ────────────────────────────────────────────────
CREATE TABLE account_lockouts (
    id              TEXT PRIMARY KEY DEFAULT ('lck_' || gen_ulid()),
    email_hash      TEXT NOT NULL,
    ip_address      INET NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 1,
    locked_until    TIMESTAMPTZ,
    last_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_lockout_email ON account_lockouts (email_hash);
CREATE INDEX idx_lockout_ip ON account_lockouts (ip_address);
```

```sql
-- ── email_verification_tokens ──────────────────────────────────────
CREATE TABLE email_verification_tokens (
    id          TEXT PRIMARY KEY DEFAULT ('evt_' || gen_ulid()),
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    token_hash  TEXT NOT NULL UNIQUE,
    expires_at  TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '24 hours'),
    used_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

```sql
-- ── password_reset_tokens ──────────────────────────────────────────
CREATE TABLE password_reset_tokens (
    id          TEXT PRIMARY KEY DEFAULT ('prt_' || gen_ulid()),
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    otp_hash    TEXT NOT NULL,                      -- SHA-256 of 6-digit OTP
    expires_at  TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '10 minutes'),
    used_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

### 1.2 User Settings & Configuration

```sql
-- ── user_settings ──────────────────────────────────────────────────
CREATE TABLE user_settings (
    user_id             TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    -- Schedule
    schedule_time       TIME NOT NULL DEFAULT '08:00:00',
    schedule_timezone   TEXT NOT NULL DEFAULT 'UTC',
    schedule_enabled    BOOLEAN NOT NULL DEFAULT TRUE,
    -- Markets (array of exchange codes)
    markets             TEXT[] NOT NULL DEFAULT ARRAY['NSE'],
    -- Analysis preferences
    risk_tolerance      TEXT NOT NULL DEFAULT 'Moderate'
                        CHECK (risk_tolerance IN ('Conservative', 'Moderate', 'Aggressive')),
    confidence_threshold INTEGER NOT NULL DEFAULT 60
                         CHECK (confidence_threshold BETWEEN 0 AND 100),
    expertise_level     TEXT NOT NULL DEFAULT 'Intermediate'
                        CHECK (expertise_level IN ('Beginner', 'Intermediate', 'Advanced')),
    -- Notifications
    notify_email        BOOLEAN NOT NULL DEFAULT TRUE,
    notify_mobile_push  BOOLEAN NOT NULL DEFAULT TRUE,
    notify_web_push     BOOLEAN NOT NULL DEFAULT FALSE,
    -- Optional portfolio context (encrypted JSON)
    portfolio_context   BYTEA,
    -- LLM provider configuration (added in migration 0002_add_llm_provider_settings)
    llm_provider        TEXT NOT NULL DEFAULT 'anthropic'
                        CHECK (llm_provider IN ('anthropic', 'openai', 'gemini', 'groq')),
    llm_model           TEXT NOT NULL DEFAULT 'claude-opus-4-8',
    llm_api_key_encrypted BYTEA,                     -- AES-256-GCM encrypted; NULL = use server default key
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE user_settings ENABLE ROW LEVEL SECURITY;
CREATE POLICY settings_self_access ON user_settings
    USING (user_id = current_setting('app.current_user_id', TRUE));
```

```sql
-- ── user_settings_history ──────────────────────────────────────────
-- Immutable audit log of settings changes
CREATE TABLE user_settings_history (
    id          TEXT PRIMARY KEY DEFAULT ('ush_' || gen_ulid()),
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    settings    JSONB NOT NULL,                     -- snapshot of old settings
    changed_by  TEXT,                               -- user_id or 'system'
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_settings_history_user ON user_settings_history (user_id, created_at DESC);
```

---

### 1.3 Notification Device Registrations

```sql
-- ── device_push_tokens ──────────────────────────────────────────────
-- Added in migration 0003_device_push_tokens
-- Stores FCM tokens for mobile (ios/android) and web push registrations.
-- Upserted by POST /notifications/device-token; removed by DELETE /notifications/device-token.
CREATE TABLE device_push_tokens (
    id              TEXT PRIMARY KEY DEFAULT ('dpt_' || gen_ulid()),
    user_id         TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    fcm_token       TEXT NOT NULL,
    device_name     TEXT,
    platform        TEXT NOT NULL CHECK (platform IN ('ios', 'android', 'web')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, fcm_token)
);

CREATE INDEX idx_device_push_tokens_user ON device_push_tokens (user_id);
```

```sql
-- ── web_push_subscriptions ─────────────────────────────────────────
CREATE TABLE web_push_subscriptions (
    sub_id      TEXT PRIMARY KEY DEFAULT ('sub_' || gen_ulid()),
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    endpoint    TEXT NOT NULL UNIQUE,
    p256dh_key  TEXT NOT NULL,
    auth_key    TEXT NOT NULL,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_webpush_user ON web_push_subscriptions (user_id);
```

---

### 1.4 Analysis Runs & Recommendations

```sql
-- ── analysis_runs ───────────────────────────────────────────────────
CREATE TABLE analysis_runs (
    run_id              TEXT PRIMARY KEY DEFAULT ('run_' || gen_ulid()),
    user_id             TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    exchange            TEXT NOT NULL,
    analysis_date       DATE NOT NULL,
    status              TEXT NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued', 'running', 'complete', 'failed', 'cancelled')),
    trigger_type        TEXT NOT NULL DEFAULT 'scheduled'
                        CHECK (trigger_type IN ('scheduled', 'manual', 'admin')),
    celery_task_id      TEXT,
    mongodb_doc_id      TEXT,                       -- reference to full report in MongoDB
    total_tokens_used   INTEGER,
    input_tokens        INTEGER,                    -- LLM input tokens (tracked per run)
    output_tokens       INTEGER,                    -- LLM output tokens
    tool_calls          INTEGER,                    -- number of tool/function calls made
    result              JSONB,                      -- top-10 recommendations summary (inline cache)
    pipeline_duration_s FLOAT,
    error_message       TEXT,
    retry_count         INTEGER NOT NULL DEFAULT 0,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    queued_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (analysis_date);

-- Monthly partitions (create via migration or pg_partman)
CREATE TABLE analysis_runs_2026_06 PARTITION OF analysis_runs
    FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');

CREATE INDEX idx_runs_user_date ON analysis_runs (user_id, analysis_date DESC);
CREATE INDEX idx_runs_status ON analysis_runs (status, queued_at DESC);
```

```sql
-- ── recommendations ─────────────────────────────────────────────────
-- Immutable — no UPDATE or DELETE in application code
CREATE TABLE recommendations (
    rec_id              TEXT PRIMARY KEY DEFAULT ('rec_' || gen_ulid()),
    run_id              TEXT NOT NULL REFERENCES analysis_runs(run_id),
    user_id             TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    analysis_date       DATE NOT NULL,
    rank                INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 10),
    ticker              TEXT NOT NULL,
    company_name        TEXT NOT NULL,
    sector              TEXT,
    exchange            TEXT NOT NULL,
    currency            TEXT NOT NULL DEFAULT 'USD',
    current_price       NUMERIC(18, 4) NOT NULL,
    confidence_score    INTEGER NOT NULL CHECK (confidence_score BETWEEN 0 AND 100),
    risk_level          TEXT NOT NULL CHECK (risk_level IN ('Low', 'Medium', 'High')),
    action              TEXT NOT NULL CHECK (action IN ('Buy', 'Hold', 'Watch')),
    rationale_points    TEXT[] NOT NULL,
    rationale_summary   TEXT NOT NULL,
    price_target_1w     NUMERIC(18, 4),
    price_target_1m     NUMERIC(18, 4),
    price_target_3m     NUMERIC(18, 4),
    stop_loss           NUMERIC(18, 4),
    position_size_pct   NUMERIC(5, 2),
    technical_score     INTEGER,
    fundamental_score   INTEGER,
    sentiment_score     INTEGER,                    -- -100 to 100
    composite_score     NUMERIC(6, 3),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (analysis_date);

CREATE TABLE recommendations_2026_06 PARTITION OF recommendations
    FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');

CREATE INDEX idx_recs_run ON recommendations (run_id);
CREATE INDEX idx_recs_user_date ON recommendations (user_id, analysis_date DESC);
CREATE INDEX idx_recs_ticker ON recommendations (ticker, analysis_date DESC);

ALTER TABLE recommendations ENABLE ROW LEVEL SECURITY;
CREATE POLICY recs_self_access ON recommendations
    USING (user_id = current_setting('app.current_user_id', TRUE));
```

```sql
-- ── recommendation_performance ──────────────────────────────────────
-- Added in migration 0004_recommendation_performance
-- Tracks actual price performance vs. recommendation entry price.
-- Populated by the update_performance Celery task (weekdays 18:00 UTC).
-- Queried by GET /performance/summary and GET /performance/history.
CREATE TABLE recommendation_performance (
    id              TEXT PRIMARY KEY DEFAULT ('rp_' || gen_ulid()),
    run_id          TEXT NOT NULL REFERENCES analysis_runs(run_id),
    ticker          TEXT NOT NULL,
    exchange        TEXT NOT NULL,
    action          TEXT NOT NULL CHECK (action IN ('Buy', 'Hold', 'Watch')),
    entry_price     NUMERIC(18, 4) NOT NULL,
    horizon         TEXT NOT NULL CHECK (horizon IN ('1w', '1m', '3m')),
    current_price   NUMERIC(18, 4),
    return_pct      NUMERIC(8, 4),
    is_profitable   BOOLEAN,
    tracked_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (run_id, ticker, horizon)
);

CREATE INDEX idx_perf_run ON recommendation_performance (run_id);
CREATE INDEX idx_perf_ticker ON recommendation_performance (ticker, tracked_at DESC);
```

---

### 1.5 Notification Logs

```sql
-- ── notification_logs ───────────────────────────────────────────────
CREATE TABLE notification_logs (
    id          TEXT PRIMARY KEY DEFAULT ('ntf_' || gen_ulid()),
    run_id      TEXT REFERENCES analysis_runs(run_id),
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    channel     TEXT NOT NULL CHECK (channel IN ('email', 'fcm', 'web_push')),
    status      TEXT NOT NULL CHECK (status IN ('sent', 'delivered', 'failed', 'bounced')),
    recipient   TEXT,                               -- email address or device_id
    provider_id TEXT,                               -- SendGrid message ID, FCM message ID
    error       TEXT,
    attempt     INTEGER NOT NULL DEFAULT 1,
    sent_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_notif_run ON notification_logs (run_id);
CREATE INDEX idx_notif_user ON notification_logs (user_id, sent_at DESC);
```

---

### 1.6 Security Audit Log

```sql
-- ── audit_log ───────────────────────────────────────────────────────
-- Append-only. No DELETE ever. Separate DB role can only INSERT + SELECT.
CREATE TABLE audit_log (
    id          TEXT PRIMARY KEY DEFAULT ('aud_' || gen_ulid()),
    user_id     TEXT,                               -- NULL for unauthenticated events
    event_type  TEXT NOT NULL,                      -- e.g., 'auth.login', 'auth.failed'
    ip_address  INET,
    user_agent  TEXT,
    resource    TEXT,                               -- affected resource
    outcome     TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
    metadata    JSONB,                              -- additional event context
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Quarterly partitions
CREATE TABLE audit_log_2026_q2 PARTITION OF audit_log
    FOR VALUES FROM ('2026-04-01') TO ('2026-07-01');

CREATE INDEX idx_audit_user ON audit_log (user_id, created_at DESC);
CREATE INDEX idx_audit_event ON audit_log (event_type, created_at DESC);
CREATE INDEX idx_audit_ip ON audit_log (ip_address, created_at DESC);
```

---

## 2. TimescaleDB Schema (Time-Series Market Data)

```sql
-- ── market_prices ───────────────────────────────────────────────────
CREATE TABLE timeseries.market_prices (
    time        TIMESTAMPTZ NOT NULL,
    symbol      TEXT NOT NULL,
    exchange    TEXT NOT NULL,
    open        NUMERIC(18, 4),
    high        NUMERIC(18, 4),
    low         NUMERIC(18, 4),
    close       NUMERIC(18, 4) NOT NULL,
    volume      BIGINT,
    interval    TEXT NOT NULL CHECK (interval IN ('1m', '5m', '1d')),
    source      TEXT NOT NULL                        -- 'alpha_vantage', 'polygon', 'yahoo'
);

-- Convert to hypertable (time-partitioned, space-partitioned by symbol)
SELECT create_hypertable(
    'timeseries.market_prices',
    'time',
    partitioning_column => 'symbol',
    number_partitions => 4
);

-- Compression after 7 days
ALTER TABLE timeseries.market_prices SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'symbol, exchange, interval',
    timescaledb.compress_orderby = 'time DESC'
);

SELECT add_compression_policy('timeseries.market_prices', INTERVAL '7 days');

-- Retention: keep 5-min data 90 days, daily data 10 years
SELECT add_retention_policy('timeseries.market_prices', INTERVAL '90 days')
WHERE interval = '5m';
```

```sql
-- ── Continuous Aggregates (pre-computed daily rollups) ──────────────
CREATE MATERIALIZED VIEW timeseries.daily_ohlcv
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 day', time) AS day,
    symbol,
    exchange,
    FIRST(open, time) AS open,
    MAX(high) AS high,
    MIN(low) AS low,
    LAST(close, time) AS close,
    SUM(volume) AS volume
FROM timeseries.market_prices
WHERE interval = '5m'
GROUP BY day, symbol, exchange
WITH NO DATA;

SELECT add_continuous_aggregate_policy('timeseries.daily_ohlcv',
    start_offset => INTERVAL '3 days',
    end_offset   => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour'
);
```

```sql
-- ── company_fundamentals ────────────────────────────────────────────
CREATE TABLE timeseries.company_fundamentals (
    reported_date   DATE NOT NULL,
    symbol          TEXT NOT NULL,
    exchange        TEXT NOT NULL,
    period          TEXT NOT NULL CHECK (period IN ('quarterly', 'annual')),
    revenue         BIGINT,
    net_income      BIGINT,
    eps             NUMERIC(10, 4),
    pe_ratio        NUMERIC(10, 4),
    pb_ratio        NUMERIC(10, 4),
    debt_to_equity  NUMERIC(10, 4),
    roe             NUMERIC(10, 4),
    fcf             BIGINT,
    dividend_yield  NUMERIC(8, 4),
    market_cap      BIGINT,
    source          TEXT NOT NULL,
    PRIMARY KEY (reported_date, symbol, period)
);
```

---

## 3. MongoDB Schema (Document Store)

Collection naming convention: snake_case, plural.

### 3.1 `analysis_runs` Collection

```json
{
  "_id": "run_01J...",
  "user_id": "usr_01J...",
  "exchange": "NSE",
  "analysis_date": "2026-06-18",
  "status": "complete",
  "pipeline": {
    "phases": [
      {
        "phase": 1,
        "agents": [
          {
            "name": "market_data",
            "status": "complete",
            "started_at": "2026-06-18T08:00:05Z",
            "completed_at": "2026-06-18T08:02:30Z",
            "tokens_used": 3240,
            "output": {
              "universe_size": 1842,
              "pre_screened_count": 48,
              "data_sources": ["Alpha Vantage", "Yahoo Finance"],
              "tickers_screened": ["RELIANCE", "INFY", "TCS", "..."]
            }
          }
        ]
      },
      {
        "phase": 2,
        "agents": [
          {
            "name": "technical_analysis",
            "status": "complete",
            "tokens_used": 8100,
            "output": {
              "top_technical_setups": [
                {
                  "ticker": "RELIANCE",
                  "technical_score": 82,
                  "patterns": ["Ascending Triangle", "Golden Cross"],
                  "key_levels": { "support": [2800, 2750], "resistance": [2900, 2950] },
                  "indicators": { "rsi_14": 58.3, "macd_histogram": 4.3 }
                }
              ]
            }
          },
          {
            "name": "fundamental_analysis",
            "status": "complete",
            "tokens_used": 9800,
            "output": { "top_fundamental_picks": ["..."] }
          },
          {
            "name": "sentiment_analysis",
            "status": "complete",
            "tokens_used": 12400,
            "output": { "high_sentiment_tickers": ["..."] }
          },
          {
            "name": "macro_context",
            "status": "complete",
            "tokens_used": 4200,
            "output": {
              "macro_risk_level": "Moderate",
              "key_factors": ["RBI held rates", "INR stable", "FII buying"],
              "sector_rotation": "rotation into IT and Pharma"
            }
          }
        ]
      }
    ],
    "total_tokens": 48320,
    "duration_seconds": 1063
  },
  "full_recommendations": [ "... (same as PostgreSQL recs with full detail)" ],
  "market_context_report": "Today's NSE analysis was conducted amid...",
  "raw_news": [
    {
      "headline": "...",
      "source": "Economic Times",
      "url": "...",
      "published_at": "2026-06-18T06:30:00Z",
      "tickers_mentioned": ["RELIANCE"],
      "sentiment": "positive",
      "sentiment_score": 72
    }
  ],
  "created_at": { "$date": "2026-06-18T08:17:43Z" }
}
```

**Indexes**:
```javascript
db.analysis_runs.createIndex({ user_id: 1, analysis_date: -1 })
db.analysis_runs.createIndex({ exchange: 1, analysis_date: -1 })
db.analysis_runs.createIndex({ created_at: 1 }, { expireAfterSeconds: 94608000 }) // 3 years TTL
```

### 3.2 `news_cache` Collection

```json
{
  "_id": "ObjectId()",
  "article_id": "sha256_of_url",
  "headline": "...",
  "body": "...",
  "source": "Reuters",
  "url": "...",
  "published_at": { "$date": "..." },
  "tickers_mentioned": ["RELIANCE", "ONGC"],
  "exchange": "NSE",
  "sentiment_score": 64,
  "fetched_at": { "$date": "..." }
}
```

**Indexes**:
```javascript
db.news_cache.createIndex({ tickers_mentioned: 1, published_at: -1 })
db.news_cache.createIndex({ exchange: 1, published_at: -1 })
db.news_cache.createIndex({ fetched_at: 1 }, { expireAfterSeconds: 604800 }) // 7-day TTL
```

---

## 4. Redis Key Schema

| Key Pattern | Type | TTL | Purpose |
|---|---|---|---|
| `session:{user_id}:{jti}` | Hash | 900s | JWT access token metadata |
| `market_data:{exchange}:{symbol}:{interval}` | String (JSON) | 900s | OHLCV cache |
| `news:{exchange}:{date}` | String (JSON) | 3600s | News cache |
| `rate_limit:{ip}:{endpoint}` | String (counter) | per window | IP rate limiting |
| `rate_limit:user:{user_id}:{endpoint}` | String (counter) | per window | User rate limiting |
| `lockout:{email_hash}` | Hash | 86400s | Login lockout |
| `pipeline:status:{run_id}` | Hash | 7200s | Pipeline progress |
| `pipeline:pubsub:{user_id}` | Channel | — | WebSocket Pub/Sub |
| `celery:{queue_name}` | List | — | Celery task queues |
| `redbeat:schedule` | Hash | — | Dynamic Celery schedules |
| `vapid:keys` | Hash | — | VAPID public/private keys |

---

## 5. Migration Strategy

### PostgreSQL (Alembic)

```bash
# Generate a migration
alembic revision --autogenerate -m "add_recommendations_table"

# Apply migrations (run before each deployment)
alembic upgrade head

# Rollback one step
alembic downgrade -1
```

**Applied migrations (current head)**:

| Revision | Name | Changes |
|---|---|---|
| 0001 | `initial_schema` | users, oauth_connections, refresh_tokens, email_verification_tokens, password_reset_tokens, user_settings, analysis_runs, recommendations, notification_logs, audit_log, ohlcv_bars, fundamentals hypertables |
| 0002 | `add_llm_provider_settings` | Adds `llm_provider`, `llm_model`, `llm_api_key_encrypted` to `user_settings`; adds `input_tokens`, `output_tokens`, `tool_calls`, `result` to `analysis_runs` |
| 0003 | `device_push_tokens` | Creates `device_push_tokens` table with UNIQUE(user_id, fcm_token) |
| 0004 | `recommendation_performance` | Creates `recommendation_performance` table with UNIQUE(run_id, ticker, horizon) |

Migration rules:
- All migrations are forward-compatible (additive changes preferred)
- Destructive changes (DROP COLUMN) go through a 3-step process: deprecate → null/remove from code → drop column in separate migration
- Never `DROP TABLE` in an automated migration without an explicit backup checkpoint

### TimescaleDB

Hypertable creation and continuous aggregate policies are managed via Alembic migrations using raw SQL (`op.execute()`).

### MongoDB

Schema changes are managed via `pymongo` scripts run during deployment. No enforced schema migration tool — documents may have optional fields added at any time. Indexes are created idempotently (`createIndex` with `{background: true}`).
