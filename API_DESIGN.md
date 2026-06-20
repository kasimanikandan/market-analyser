# API Design — AI Agent-Based Autonomous Share Market Analyzer

**Version**: 1.0  
**Base URL**: `https://api.marketanalyser.com/api/v1`  
**Auth**: Bearer JWT (RS256) in `Authorization` header, or httpOnly cookie `access_token`  
**Format**: JSON request/response, `Content-Type: application/json`

---

## Authentication

### POST `/auth/register`

Register a new user.

**Request**:
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "full_name": "Mani Kumar"
}
```

**Response** `201`:
```json
{
  "user_id": "usr_01J...",
  "email": "user@example.com",
  "full_name": "Mani Kumar",
  "email_verified": false,
  "created_at": "2026-06-18T08:00:00Z"
}
```

**Errors**: `400` (validation), `409` (email already registered)

---

### POST `/auth/login`

Login with email and password.

**Request**:
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "device_name": "Chrome on MacBook"
}
```

**Response** `200`:
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 900,
  "user": {
    "user_id": "usr_01J...",
    "email": "user@example.com",
    "full_name": "Mani Kumar",
    "role": "user"
  }
}
```
Web: Sets httpOnly cookies `access_token` + `refresh_token`.  
Mobile: Returns `refresh_token` in response body.

**Errors**: `401` (invalid credentials), `423` (account locked), `403` (email not verified)

---

### POST `/auth/token/refresh`

Get a new access token using a refresh token.

**Request** (mobile — body):
```json
{ "refresh_token": "..." }
```
Web: Reads from httpOnly cookie automatically.

**Response** `200`:
```json
{
  "access_token": "eyJ...",
  "expires_in": 900
}
```

---

### POST `/auth/logout`

Invalidate current session.

**Auth**: Required  
**Response** `204`: No content. Refresh token deleted from DB.

---

### POST `/auth/logout/all`

Invalidate all sessions (all devices).

**Auth**: Required  
**Response** `204`

---

### POST `/auth/verify-email`

Validate an email verification token sent at registration.

**Query**: `?token={token}` (the token from the verification email link)  
**Response** `204`: No content. Sets `email_verified = true` on the user.  
**Errors**: `400` (token invalid or expired), `409` (already verified)

---

### POST `/auth/password/reset/request`

Request a password reset OTP.

**Request**: `{ "email": "user@example.com" }`  
**Response** `204`: No content. If the email exists, a 6-digit OTP is sent via SendGrid. Response is always 204 to prevent email enumeration.

---

### POST `/auth/password/reset/confirm`

Confirm password reset with OTP.

**Request**:
```json
{
  "email": "user@example.com",
  "otp": "847291",
  "new_password": "NewSecurePass456!"
}
```
**Response** `204`: No content. Password updated, all existing sessions invalidated.  
**Errors**: `400` (OTP invalid or expired), `422` (password fails complexity rules)

---

### GET `/auth/oauth/google`

Initiate Google OAuth2 flow. Returns redirect URL.

**Response** `200`: `{ "authorization_url": "https://accounts.google.com/..." }`

---

### GET `/auth/oauth/google/callback`

Handle OAuth callback. Issues JWT.

**Query**: `?code=...&state=...`  
**Response**: Redirect to frontend with session cookie set.

---

## User Profile

### GET `/users/me`

Get current user profile.

**Auth**: Required  
**Response** `200`:
```json
{
  "user_id": "usr_01J...",
  "email": "user@example.com",
  "full_name": "Mani Kumar",
  "role": "user",
  "email_verified": true,
  "mfa_enabled": false,
  "created_at": "2026-06-18T08:00:00Z",
  "last_login_at": "2026-06-18T07:50:00Z"
}
```

---

### PATCH `/users/me`

Update profile.

**Auth**: Required  
**Request**: `{ "full_name": "Mani Kumar Kasi" }`  
**Response** `200`: Updated user object.

---

### DELETE `/users/me`

Request account deletion (GDPR Article 17). Scheduled for 30-day purge.

**Auth**: Required  
**Request**: `{ "confirm": true, "reason": "No longer needed" }`  
**Response** `202`: `{ "message": "Account scheduled for deletion in 30 days.", "deletion_date": "2026-07-18T00:00:00Z" }`

---

## User Settings

### GET `/settings`

Get current user settings.

**Auth**: Required  
**Response** `200`:
```json
{
  "schedule": {
    "time": "08:00",
    "timezone": "Asia/Kolkata",
    "enabled": true,
    "next_run_at": "2026-06-19T02:30:00Z"
  },
  "markets": ["NSE", "BSE"],
  "risk_tolerance": "Moderate",
  "confidence_threshold": 65,
  "notifications": {
    "email": true,
    "mobile_push": true,
    "web_push": false
  },
  "report_language": "en",
  "expertise_level": "Intermediate",
  "llm_provider": "anthropic",
  "llm_model": "claude-opus-4-8",
  "llm_api_key_set": false
}
```

Note: `llm_api_key_set` is a boolean — the actual key is never returned in any response.

---

### PUT `/settings`

Update all settings (full replace). Now also accepts LLM provider configuration.

**Auth**: Required  
**Request**: Settings object. Additional accepted fields:
```json
{
  "llm_provider": "openai",
  "llm_model": "gpt-4o",
  "llm_api_key": "sk-..."
}
```
`llm_api_key` is write-only and is encrypted at rest (AES-256-GCM). It is never returned by GET.  
**Response** `200`: Updated settings + `{ "next_run_at": "..." }`

---

### PATCH `/settings`

Partially update settings.

**Auth**: Required  
**Request**: Partial settings object.  
**Response** `200`: Full updated settings.

---

### GET `/settings/providers`

List available LLM providers and their supported models (from the server's PROVIDER_REGISTRY).

**Auth**: Required  
**Response** `200`:
```json
{
  "providers": [
    {
      "id": "anthropic",
      "name": "Anthropic",
      "models": ["claude-opus-4-8", "claude-sonnet-4-5", "claude-haiku-3-5"]
    },
    {
      "id": "openai",
      "name": "OpenAI",
      "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"]
    },
    {
      "id": "gemini",
      "name": "Google Gemini",
      "models": ["gemini-1.5-pro", "gemini-1.5-flash"]
    },
    {
      "id": "groq",
      "name": "Groq",
      "models": ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"]
    }
  ]
}
```

---

## Recommendations

### GET `/recommendations`

Get recommendations with optional filters.

**Auth**: Required  
**Query params**:

| Param | Type | Default | Description |
|---|---|---|---|
| `date` | `YYYY-MM-DD` | today | Analysis date |
| `market` | string | all | Filter by exchange (e.g., `NSE`) |
| `action` | string | all | Filter: `Buy`, `Hold`, `Watch` |
| `risk_level` | string | all | Filter: `Low`, `Medium`, `High` |
| `min_confidence` | int | 0 | Minimum confidence score (0–100) |

**Response** `200`:
```json
{
  "analysis_date": "2026-06-18",
  "market": "NSE",
  "run_id": "run_01J...",
  "status": "complete",
  "completed_at": "2026-06-18T08:17:43Z",
  "macro_risk_level": "Moderate",
  "market_context": "Nifty 50 up 0.8% on positive CPI data. Broad-based buying...",
  "recommendations": [
    {
      "rank": 1,
      "ticker": "RELIANCE",
      "company_name": "Reliance Industries Ltd",
      "sector": "Energy / Conglomerate",
      "exchange": "NSE",
      "current_price": 2847.50,
      "currency": "INR",
      "confidence_score": 87,
      "risk_level": "Medium",
      "action": "Buy",
      "rationale_points": [
        "RSI(14) at 58 with MACD bullish crossover on weekly chart",
        "Revenue growth 18% YoY with expanding Jio margins",
        "Positive analyst sentiment after Q4 results beat"
      ],
      "rationale_summary": "Reliance shows strong technical momentum combined with fundamental strength...",
      "price_target_1w": 2920.00,
      "price_target_1m": 3050.00,
      "price_target_3m": 3250.00,
      "stop_loss": 2700.00,
      "position_size_pct": 8.0,
      "technical_score": 82,
      "fundamental_score": 91,
      "sentiment_score": 45,
      "composite_score": 85.7,
      "disclaimer": "AI-generated analysis. Not financial advice."
    }
  ],
  "total_tokens_used": 48320,
  "data_sources": ["Alpha Vantage", "Yahoo Finance", "NewsAPI"]
}
```

---

### GET `/recommendations/{run_id}`

Get a specific analysis run by ID.

**Auth**: Required  
**Response** `200`: Same schema as above.  
**Errors**: `404` if run not found or belongs to different user.

---

### GET `/recommendations/{run_id}/stocks/{ticker}`

Get detailed analysis for one stock within a run.

**Auth**: Required  
**Response** `200`:
```json
{
  "run_id": "run_01J...",
  "ticker": "RELIANCE",
  "technical_analysis": {
    "indicators": {
      "rsi_14": 58.3,
      "macd": { "macd": 12.4, "signal": 8.1, "histogram": 4.3 },
      "ema_20": 2810.0,
      "ema_50": 2750.0,
      "ema_200": 2600.0,
      "bollinger_upper": 2950.0,
      "bollinger_lower": 2670.0,
      "volume_sma_20": 8500000,
      "atr_14": 45.2
    },
    "patterns_detected": ["Ascending Triangle", "Golden Cross (EMA20/EMA50)"],
    "support_levels": [2800.0, 2750.0, 2700.0],
    "resistance_levels": [2900.0, 2950.0, 3000.0],
    "ai_interpretation": "Strong bullish setup with price consolidating above 20-day EMA..."
  },
  "fundamental_analysis": {
    "pe_ratio": 28.4,
    "pb_ratio": 2.1,
    "eps_growth_yoy": 22.3,
    "revenue_growth_yoy": 18.1,
    "debt_to_equity": 0.38,
    "roe": 14.2,
    "fcf_yield": 3.8,
    "dividend_yield": 0.4,
    "ai_interpretation": "Solid fundamental profile with improving margins..."
  },
  "sentiment_analysis": {
    "news_sentiment_score": 62,
    "social_sentiment_score": 38,
    "analyst_consensus": "Buy",
    "analyst_target_price": 3100.0,
    "recent_news": [
      {
        "headline": "Reliance Industries reports record Q4 profit",
        "source": "Economic Times",
        "published_at": "2026-06-15T10:30:00Z",
        "sentiment": "positive"
      }
    ],
    "ai_interpretation": "Positive news flow driven by Q4 beat and JioFinance launch..."
  }
}
```

---

### GET `/recommendations/history`

Paginated history of all analysis runs.

**Auth**: Required  
**Query**: `?page=1&per_page=20&market=NSE&start_date=2026-01-01&end_date=2026-06-18`  
**Response** `200`:
```json
{
  "items": [
    {
      "run_id": "run_01J...",
      "analysis_date": "2026-06-18",
      "market": "NSE",
      "status": "complete",
      "top_pick": { "ticker": "RELIANCE", "action": "Buy", "confidence_score": 87 },
      "completed_at": "2026-06-18T08:17:43Z"
    }
  ],
  "total": 120,
  "page": 1,
  "per_page": 20,
  "total_pages": 6
}
```

---

### GET `/recommendations/performance`

Performance tracking of past recommendations.

**Auth**: Required  
**Query**: `?market=NSE&period=3m`  
**Response** `200`:
```json
{
  "period": "3m",
  "market": "NSE",
  "total_recommendations": 180,
  "performance": {
    "positive_return": 112,
    "negative_return": 45,
    "neutral": 23,
    "hit_rate_pct": 62.2,
    "avg_return_pct": 4.8,
    "best_performer": { "ticker": "TATAPOWER", "return_pct": 38.2 },
    "worst_performer": { "ticker": "YESBANK", "return_pct": -12.1 }
  },
  "by_action": {
    "Buy": { "count": 140, "avg_return_pct": 6.2, "hit_rate_pct": 68.0 },
    "Hold": { "count": 30, "avg_return_pct": 1.1, "hit_rate_pct": 53.0 },
    "Watch": { "count": 10, "avg_return_pct": 0.8, "hit_rate_pct": 50.0 }
  }
}
```

---

## Analysis Pipeline

### POST `/analysis/trigger`

Manually trigger an analysis run outside the schedule.

**Auth**: Required  
**Request**:
```json
{
  "exchange": "NSE",
  "reason": "Manual trigger for testing"
}
```
**Response** `202`:
```json
{
  "run_id": "run_01J...",
  "status": "queued",
  "estimated_completion": "2026-06-18T09:20:00Z",
  "message": "Analysis queued. Connect to WebSocket /ws/pipeline/{run_id} for live progress."
}
```

---

### GET `/analysis/runs/{run_id}/status`

Poll status of an analysis run.

**Auth**: Required  
**Response** `200`:
```json
{
  "run_id": "run_01J...",
  "status": "running",
  "progress_pct": 45,
  "current_agent": "sentiment_analysis",
  "agents_complete": ["market_data", "technical_analysis"],
  "agents_pending": ["sentiment_analysis", "macro_context", "recommendation_engine", "report_generation"],
  "started_at": "2026-06-18T08:00:02Z",
  "estimated_completion": "2026-06-18T08:17:00Z"
}
```

---

## Notifications

### GET `/notifications/settings`

Get push notification registration status.

**Auth**: Required  
**Response** `200`:
```json
{
  "web_push_subscribed": true,
  "fcm_devices": [
    { "device_id": "dev_01J...", "device_name": "Pixel 8", "registered_at": "2026-06-01T..." }
  ]
}
```

---

### POST `/notifications/device-token`

Upsert an FCM device token. Creates the record if it does not exist; updates `updated_at` if (user_id, fcm_token) already exists. Supports iOS, Android, and web (browser) tokens.

**Auth**: Required  
**Request**:
```json
{
  "fcm_token": "dXMxM...",
  "device_name": "iPhone 16 Pro",
  "platform": "ios"
}
```
`platform` must be one of `ios`, `android`, `web`.  
**Response** `204`: No content.

---

### DELETE `/notifications/device-token`

Remove an FCM device token from the user's account.

**Auth**: Required  
**Request**: `{ "fcm_token": "dXMxM..." }`  
**Response** `204`: No content.

---

### GET `/notifications/vapid-key`

Get the VAPID public key needed to create a Web Push subscription in the browser.

**Auth**: Required  
**Response** `200`:
```json
{
  "public_key": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFgDzkrxZJjSgSnfckjBJuBkr3qBUYIHBQFLXYp5Nksh8U"
}
```

---

### POST `/notifications/web-push/subscribe`

Store a Web Push subscription (PushSubscriptionJSON from the browser PushManager API).

**Auth**: Required  
**Request** (PushSubscriptionJSON):
```json
{
  "endpoint": "https://fcm.googleapis.com/fcm/send/...",
  "keys": {
    "p256dh": "...",
    "auth": "..."
  }
}
```
**Response** `204`: No content.

---

### POST `/notifications/web-push/unsubscribe`

Remove a Web Push subscription.

**Auth**: Required  
**Response** `204`

---

### POST `/notifications/fcm/register`

Register an FCM device token (legacy endpoint — prefer `POST /notifications/device-token`).

**Auth**: Required  
**Request**: `{ "fcm_token": "...", "device_name": "iPhone 16 Pro", "platform": "ios" }`  
**Response** `201`: `{ "device_id": "dev_01J..." }`

---

### DELETE `/notifications/fcm/devices/{device_id}`

Remove an FCM device registration.

**Auth**: Required  
**Response** `204`

---

## Performance

### GET `/performance/summary`

Get aggregated hit rates and average returns for the current user's recommendations, grouped by horizon.

**Auth**: Required  
**Response** `200`:
```json
{
  "summary": {
    "1w": {
      "total_tracked": 45,
      "profitable": 28,
      "hit_rate_pct": 62.2,
      "avg_return_pct": 1.8
    },
    "1m": {
      "total_tracked": 40,
      "profitable": 26,
      "hit_rate_pct": 65.0,
      "avg_return_pct": 4.3
    },
    "3m": {
      "total_tracked": 30,
      "profitable": 21,
      "hit_rate_pct": 70.0,
      "avg_return_pct": 9.1
    }
  }
}
```

---

### GET `/performance/history`

Paginated list of tracked recommendation performance records.

**Auth**: Required  
**Query params**:

| Param | Type | Default | Description |
|---|---|---|---|
| `horizon` | `1w\|1m\|3m` | all | Filter by horizon |
| `page` | int | 1 | Page number |
| `per_page` | int | 20 | Results per page |

**Response** `200`:
```json
{
  "items": [
    {
      "run_id": "run_01J...",
      "ticker": "RELIANCE",
      "exchange": "NSE",
      "action": "Buy",
      "entry_price": 2847.50,
      "horizon": "1m",
      "current_price": 2980.00,
      "return_pct": 4.66,
      "is_profitable": true,
      "tracked_at": "2026-07-18T18:00:00Z"
    }
  ],
  "total": 40,
  "page": 1,
  "per_page": 20,
  "total_pages": 2
}
```

---

## Market Data

### GET `/markets`

List all supported markets.

**Auth**: Required  
**Response** `200`:
```json
{
  "markets": [
    {
      "exchange": "NSE",
      "name": "National Stock Exchange of India",
      "country": "India",
      "currency": "INR",
      "timezone": "Asia/Kolkata",
      "trading_hours": "09:15–15:30",
      "is_open_today": true,
      "next_open": "2026-06-19T03:45:00Z"
    }
  ]
}
```

---

### GET `/markets/{exchange}/indices`

Get current index values for an exchange.

**Auth**: Required  
**Response** `200`:
```json
{
  "exchange": "NSE",
  "indices": [
    {
      "symbol": "NIFTY50",
      "name": "Nifty 50",
      "value": 23847.55,
      "change": 182.30,
      "change_pct": 0.77,
      "as_of": "2026-06-18T10:30:00Z"
    }
  ]
}
```

---

## Admin Endpoints

All admin endpoints require `role=admin`.

### GET `/admin/users`

List all users with settings summary.

**Auth**: Admin  
**Query**: `?page=1&per_page=50&search=mani`  
**Response** `200`: Paginated user list including each user's role, email_verified status, schedule settings, and last analysis date.

---

### GET `/admin/system/health`

Detailed system health — checks connectivity and latency for all services.

**Auth**: Admin  
**Response** `200`:
```json
{
  "status": "healthy",
  "services": {
    "postgres": { "status": "up", "latency_ms": 2 },
    "redis": { "status": "up", "latency_ms": 0.5 },
    "mongodb": { "status": "up", "latency_ms": 5 },
    "celery": { "status": "up", "queue_depth": 3 }
  }
}
```

---

### GET `/admin/pipelines`

Paginated list of analysis runs across all users.

**Auth**: Admin  
**Query**: `?page=1&per_page=50&status=failed&user_id=usr_01J...`  
**Response** `200`:
```json
{
  "items": [
    {
      "run_id": "run_01J...",
      "user_id": "usr_01J...",
      "exchange": "NSE",
      "status": "complete",
      "trigger_type": "scheduled",
      "input_tokens": 18400,
      "output_tokens": 6200,
      "tool_calls": 14,
      "pipeline_duration_s": 87.4,
      "queued_at": "2026-06-21T02:30:00Z",
      "completed_at": "2026-06-21T02:31:27Z"
    }
  ],
  "total": 310,
  "page": 1,
  "per_page": 50,
  "total_pages": 7
}
```

---

### GET `/admin/usage`

Aggregated token usage stats, run status breakdown, and top exchanges.

**Auth**: Admin  
**Response** `200`:
```json
{
  "token_usage": {
    "total_input_tokens": 2840000,
    "total_output_tokens": 940000,
    "total_tool_calls": 12400
  },
  "runs_by_status": {
    "complete": 298,
    "failed": 8,
    "queued": 4,
    "running": 0,
    "cancelled": 0
  },
  "top_exchanges": [
    { "exchange": "NSE", "run_count": 180 },
    { "exchange": "NASDAQ", "run_count": 95 }
  ]
}
```

---

### POST `/admin/analysis/trigger/{user_id}`

Admin-override: trigger an analysis run on behalf of a specific user.

**Auth**: Admin  
**Path param**: `user_id` — the target user  
**Query param**: `?exchange=NSE`  
**Response** `202`:
```json
{
  "run_id": "run_01J...",
  "status": "queued",
  "user_id": "usr_01J...",
  "exchange": "NSE"
}
```

---

## WebSocket API

### `WS /ws/pipeline/{run_id}`

Subscribe to live pipeline progress for a specific run.

**Auth**: `?token={access_token}` query parameter  

**Server → Client events**:
```json
{ "type": "analysis.started",        "run_id": "...", "exchange": "NSE", "timestamp": "..." }
{ "type": "analysis.agent_started",  "run_id": "...", "agent": "market_data" }
{ "type": "analysis.agent_complete", "run_id": "...", "agent": "market_data", "duration_ms": 8200 }
{ "type": "analysis.complete",       "run_id": "...", "summary": { "top_ticker": "RELIANCE", "confidence": 87 } }
{ "type": "analysis.failed",         "run_id": "...", "error": "Market data unavailable", "retryable": true }
{ "type": "ping" }
```

**Client → Server messages**:
```json
{ "type": "pong" }
```

Heartbeat: server sends `ping` every 30s; client must respond with `pong` within 10s or connection is closed.

---

## Error Format

All error responses use this structure:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      { "field": "email", "issue": "Invalid email format" }
    ]
  }
}
```

**Standard error codes**:

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Request body/query param invalid |
| 401 | `UNAUTHORIZED` | Missing or invalid JWT |
| 403 | `FORBIDDEN` | Insufficient permissions |
| 404 | `NOT_FOUND` | Resource does not exist |
| 409 | `CONFLICT` | Resource already exists (e.g., duplicate email) |
| 422 | `UNPROCESSABLE` | Semantically invalid (e.g., end date before start date) |
| 423 | `ACCOUNT_LOCKED` | Account temporarily locked |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Unexpected server error (generic) |
| 503 | `SERVICE_UNAVAILABLE` | Dependent service down (market data API, etc.) |

---

## Pagination

All list endpoints support:

```
GET /recommendations/history?page=1&per_page=20
```

Response includes:
```json
{
  "items": [...],
  "total": 120,
  "page": 1,
  "per_page": 20,
  "total_pages": 6
}
```

---

## VAPID Public Key

### GET `/notifications/vapid-key`

Get the VAPID public key needed to create a Web Push subscription in the browser. Used by the `useWebPush` hook in the web frontend.

**Auth**: Required  
**Response** `200`:
```json
{
  "public_key": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFgDzkrxZJjSgSnfckjBJuBkr3qBUYIHBQFLXYp5Nksh8U"
}
```

> **Note**: The legacy path `GET /notifications/web-push/vapid-public-key` was present in the original API design. The implemented path is `GET /notifications/vapid-key`.
