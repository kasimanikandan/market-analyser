# Security Policies & Implementation Guidelines

**Version**: 1.0  
**Date**: 2026-06-18  
**Classification**: Internal — Development Reference

---

## 1. Security Principles

This application is designed with **Defense in Depth** as the primary security principle:

1. **Least Privilege**: Every component has only the permissions it needs and nothing more.
2. **Zero Trust**: Every request is authenticated and authorized regardless of origin.
3. **Fail Secure**: On error, deny access rather than grant it.
4. **Defense in Depth**: Multiple independent security layers — a failure in one does not expose the system.
5. **Secure by Default**: Security controls are on by default; users/admins opt out, not in.
6. **Immutable Audit Trail**: Security events are write-once; never deleted.

---

## 2. OWASP Top 10 Mitigations

### A01: Broken Access Control

**Controls**:
- Role-Based Access Control (RBAC) enforced at the API layer via FastAPI dependencies
- Row-Level Security (RLS) in PostgreSQL — users can only query their own rows
- Object-level authorization: every service method checks `resource.user_id == current_user.id` before operating
- Admin endpoints (`/api/v1/admin/*`) protected by `require_admin` dependency; not exposed via Nginx in production (internal-only port)
- Horizontal privilege escalation tests in integration test suite

### A02: Cryptographic Failures

**Controls**:
- TLS 1.3 enforced for all external connections (Nginx `ssl_protocols TLSv1.3`)
- TLS 1.2 minimum for internal service-to-service communication
- JWT signing: RS256 (asymmetric) — private key never leaves the backend pod
- Password hashing: bcrypt with cost factor 12 (Passlib)
- Sensitive fields (email, name) encrypted at rest with AES-256-GCM in PostgreSQL using `pgcrypto`
- API keys for external services encrypted at rest in the secrets manager
- HSTS header: `max-age=31536000; includeSubDomains; preload`

### A03: Injection

**Controls**:
- SQLAlchemy ORM with parameterized queries — no raw SQL string interpolation
- MongoDB PyMongo with typed query operators — no `$where` clause with user input
- Redis keys prefixed with namespace constants — no user-controlled key names
- All user inputs validated by Pydantic schemas at the API boundary (type checking, length limits, regex patterns)
- HTML content from users sanitized with `bleach` (allow-list of safe tags)
- Stock ticker symbols validated against a regex `^[A-Z0-9.]{1,10}$` before use in any query

### A04: Insecure Design

**Controls**:
- Threat model reviewed at design phase (documented in this file)
- Separate authentication and authorization layers
- Financial recommendations carry a mandatory AI-generated disclaimer — cannot be disabled
- Rate limiting designed to prevent enumeration attacks (identical error messages for "user not found" and "wrong password")
- Password reset uses time-limited, single-use tokens (HMAC-SHA256, 10-minute expiry)

### A05: Security Misconfiguration

**Controls**:
- OpenAPI docs disabled in production (`docs_url=None` when `DEBUG=False`)
- Error responses never expose stack traces to clients
- Default credentials disabled for all services (Postgres, Redis, MongoDB)
- Docker containers run as non-root users (`USER app`)
- Minimal Docker base images (Python `slim`, Node.js `alpine`)
- `.env` files never committed; `.gitignore` enforced
- Secrets managed via environment variables injected at deploy time (AWS Secrets Manager / Docker secrets)
- `EXPOSE` only necessary ports in Dockerfiles

### A06: Vulnerable and Outdated Components

**Controls**:
- `pip-audit` scans Python dependencies in CI on every PR
- `pnpm audit` scans Node.js dependencies in CI on every PR
- Renovate Bot submits automated PRs for dependency updates
- Docker base image versions pinned (no `latest` tag)
- CVE alert subscriptions for all major dependencies (GitHub Dependabot)

### A07: Identification and Authentication Failures

**Controls**:
- Account lockout: 5 failed attempts → 15-minute lockout → exponential backoff (up to 24h)
- Brute-force protection on login endpoint (5 req/min per IP via Nginx + slowapi)
- JWT refresh token rotation: old token immediately invalidated on use
- JWT tokens stored in httpOnly, Secure, SameSite=Strict cookies (web)
- Mobile tokens in OS keychain via Expo SecureStore
- TOTP/FIDO2 MFA available (optional, defaults off, admin can mandate)
- Session invalidation on password change (all existing refresh tokens revoked)
- Concurrent session limit: 5 devices per user (oldest session revoked on exceed)

### A08: Software and Data Integrity Failures

**Controls**:
- Docker images signed with Docker Content Trust
- CI/CD pipeline uses pinned action versions (SHA refs, not tags)
- Database migrations require explicit review and approval in PR
- AI analysis results stored with a hash of input data — tampering is detectable
- Webhook signatures verified before processing (Stripe-style HMAC)

### A09: Security Logging and Monitoring Failures

**Controls**:
- All authentication events logged: login attempt, success, failure, logout, token refresh
- All authorization failures logged with user_id, resource, action
- Failed API calls logged with rate limit hits, 401s, 403s, 500s
- Correlation ID on every log line — trace a request through all services
- Logs written to append-only log streams (CloudWatch / Loki)
- Real-time alerting: Grafana alert on error rate > 1%, failed logins > 10/min

### A10: Server-Side Request Forgery (SSRF)

**Controls**:
- All outbound HTTP calls use an allowlist of permitted external domains
- Market data API URLs are configured via environment variables — never user-supplied
- Webhook URLs are validated against the allowlist before registration
- Internal service URLs (`redis://`, `postgres://`) are never derived from user input
- `httpx` timeout set globally: connect=5s, read=30s (prevents slow SSRF attacks)

---

## 3. Authentication Implementation

### 3.1 JWT Token Lifecycle

```
Login Request
    │
    ├── Validate credentials (bcrypt verify)
    ├── Check account lockout status
    ├── Generate access_token (RS256, 15-min exp)
    ├── Generate refresh_token (256-bit random, hashed in DB)
    ├── Store refresh_token hash + device metadata in DB
    └── Return:
        - access_token in httpOnly cookie (web)
        - refresh_token in httpOnly cookie (web)
        - access_token in response body (mobile — stored in SecureStore)

Token Refresh
    │
    ├── Validate refresh_token signature (HMAC-SHA256)
    ├── Look up token hash in DB — must exist and not be revoked
    ├── Issue new access_token
    ├── Issue new refresh_token (rotation: old one deleted)
    └── Return new tokens

Logout
    │
    ├── Delete refresh_token from DB (immediate invalidation)
    └── Clear cookies (web)
```

### 3.2 Password Policy

| Rule | Value |
|---|---|
| Minimum length | 12 characters |
| Maximum length | 128 characters (prevents DoS via long bcrypt input) |
| Complexity | Must contain: uppercase, lowercase, digit, special character |
| Breach check | Checked against HaveIBeenPwned API (k-anonymity model — password never sent) |
| History | Last 5 passwords cannot be reused |
| Hashing | bcrypt, cost factor 12 |

### 3.3 OAuth2 Flow

```
User clicks "Continue with Google"
    │
    │  1. Frontend initiates Authorization Code + PKCE flow
    │     (code_challenge = SHA256(code_verifier))
    │
    ▼
Google Authorization Server
    │
    │  2. User consents, Google redirects to /auth/callback?code=...
    │
    ▼
Backend /api/v1/auth/google/callback
    │
    │  3. Exchange code + code_verifier for Google tokens
    │  4. Fetch user profile from Google userinfo endpoint
    │  5. Upsert user in PostgreSQL (email = primary key)
    │  6. Issue our own JWT (Google token never stored)
    │
    ▼
Frontend receives our JWT
```

---

## 4. API Security

### 4.1 Rate Limiting Configuration

| Endpoint | Rate Limit | Window |
|---|---|---|
| `POST /auth/login` | 5 requests | per minute per IP |
| `POST /auth/register` | 3 requests | per hour per IP |
| `POST /auth/password-reset` | 3 requests | per hour per email |
| `GET /recommendations/*` | 60 requests | per minute per user |
| `PUT /settings/*` | 10 requests | per minute per user |
| `GET /admin/*` | 30 requests | per minute per admin |
| All other endpoints | 100 requests | per minute per user |

Rate limit headers included in all responses: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

### 4.2 HTTP Security Headers

```nginx
# Nginx configuration
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "DENY" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
add_header Content-Security-Policy "
  default-src 'self';
  script-src 'self' 'nonce-{NONCE}';
  style-src 'self' 'unsafe-inline';
  img-src 'self' data: https://assets.polygon.io https://logo.clearbit.com;
  connect-src 'self' wss://{DOMAIN} https://api.anthropic.com;
  font-src 'self';
  frame-ancestors 'none';
" always;
```

### 4.3 CORS Configuration

```python
# backend/app/core/config.py
ALLOWED_ORIGINS = [
    "https://marketanalyser.com",
    "https://www.marketanalyser.com",
    # Dev only (stripped in production):
    "http://localhost:3000",
]
```

---

## 5. Data Security

### 5.1 Sensitive Data Classification

| Data Type | Classification | Storage | Encryption |
|---|---|---|---|
| Email address | PII | PostgreSQL | AES-256-GCM (pgcrypto) |
| Full name | PII | PostgreSQL | AES-256-GCM (pgcrypto) |
| Password hash | Sensitive | PostgreSQL | bcrypt (self-encrypting) |
| Refresh token (hash) | Sensitive | PostgreSQL | SHA-256 hash stored |
| JWT private key | Secret | Secrets Manager | Hardware HSM (prod) |
| API keys (external) | Secret | Secrets Manager | Never in DB |
| Market data | Public | TimescaleDB / MongoDB | TLS in transit only |
| Analysis results | Internal | PostgreSQL / MongoDB | TLS in transit only |
| FCM device tokens | Sensitive | PostgreSQL | AES-256-GCM (pgcrypto) |

### 5.2 Database Security

**PostgreSQL**:
- Separate DB users per service: `api_user` (SELECT, INSERT, UPDATE), `migration_user` (DDL), `readonly_user` (SELECT only — used by Grafana)
- Revoke `PUBLIC` schema privileges
- Enable `ssl_mode=require` for all connections
- Audit logging via `pgaudit` extension (logs all reads/writes on sensitive tables)
- Row-Level Security policies on `users`, `user_settings`, `recommendations` tables

**Redis**:
- Password authentication (`requirepass`)
- TLS for client connections in production
- Keyspace notifications disabled (prevents information leakage)
- `rename-command FLUSHALL ""` and `rename-command CONFIG ""` to disable dangerous commands

**MongoDB**:
- Authentication enabled (SCRAM-SHA-256)
- TLS for all connections
- `analysis_runs` collection: user documents are prefixed with `user_id` to prevent cross-user access at query level
- No `$where` operator allowed in application queries

### 5.3 Secrets Management

**Development**: `.env` file (gitignored). Template in `.env.example` with placeholder values.

**Production**: AWS Secrets Manager (preferred) or HashiCorp Vault. Secrets injected as environment variables at container start via ECS task definitions or Kubernetes Secrets.

Rotation policy:
- JWT RS256 key pair: rotate every 90 days (zero-downtime: serve new + old public key during transition)
- External API keys: rotate per-provider guidelines
- Database passwords: rotate every 90 days via Secrets Manager rotation lambda

---

## 6. Infrastructure Security

### 6.1 Network Segmentation

```
Internet
    │
    ▼
[DMZ — Nginx on port 443/80]
    │
    ▼
[Application Subnet — FastAPI, Next.js]
    │
    ▼
[Data Subnet — PostgreSQL, Redis, MongoDB]
    (not accessible from internet)
```

- Security groups / firewall rules:
  - Port 443 (HTTPS): public → Nginx only
  - Port 80 (HTTP): public → Nginx (redirect to 443)
  - Port 8000 (API): Nginx → FastAPI only
  - Port 3000 (Web): Nginx → Next.js only
  - Port 5432 (PostgreSQL): FastAPI/Celery → DB only
  - Port 6379 (Redis): FastAPI/Celery → Redis only
  - Port 27017 (MongoDB): FastAPI/Celery → MongoDB only

### 6.2 Container Security

- Non-root user in all Dockerfiles: `RUN addgroup -S app && adduser -S app -G app && USER app`
- Read-only filesystem where possible (`--read-only` docker flag)
- No privileged containers
- Resource limits: CPU and memory limits on every container to prevent noisy-neighbor DoS
- Trivy vulnerability scan on Docker images in CI (fail build on HIGH/CRITICAL CVEs)

### 6.3 Dependency Supply Chain

- `pip-audit` scans Python packages against PyPI Advisory Database
- `pnpm audit` scans Node.js packages against npm Advisory Database
- Docker base images from official repositories only (verified publishers)
- SHA-pinned GitHub Actions (e.g., `uses: actions/checkout@v4` → pinned to SHA)

---

## 7. AI-Specific Security

### 7.1 Prompt Injection Prevention

The AI agents receive market data and analysis results as tool outputs — not raw user text. This minimizes prompt injection surface:

- User-controlled text (e.g., custom notes) is never inserted into system prompts or Claude messages directly
- Any user text included in prompts is quoted and clearly labeled as "user-provided content"
- Agent outputs are validated against Pydantic schemas — unexpected fields (potential injection artifacts) are rejected
- Agent tool calls use strict input schemas (`additionalProperties: false`) — extra fields from AI output are not passed to tools

### 7.2 Claude API Key Security

- API key stored in Secrets Manager; injected as environment variable
- Key scoped to minimum required permissions (no organization admin rights)
- Rate limit monitoring: alert at 80% of daily token budget
- Usage logs reviewed monthly for anomalies

### 7.3 Financial Disclaimer Enforcement

The `ReportGenerationAgent` hard-codes the disclaimer string in its system prompt:

```
ALWAYS include this exact disclaimer at the end of every report and every recommendation:
"⚠️ DISCLAIMER: This analysis is generated by an AI system and is for informational 
purposes only. It does not constitute financial advice. Past performance does not 
guarantee future results. Always consult a licensed financial advisor before making 
investment decisions. By using this service, you acknowledge you have read and agreed 
to the Terms of Service."
```

The disclaimer is also enforced in the Pydantic `AnalysisResult` model as a required field with a fixed default — it cannot be absent from the stored record.

---

## 8. Incident Response

### 8.1 Security Event Classification

| Severity | Examples | Response Time |
|---|---|---|
| P1 Critical | Active breach, data exfiltration, DB compromise | Immediate (< 1 hour) |
| P2 High | Compromised API key, account takeover spike | < 4 hours |
| P3 Medium | Elevated 401/403 rates, dependency CVE (CVSS ≥ 7) | < 24 hours |
| P4 Low | Dependency CVE (CVSS < 7), configuration drift | Next sprint |

### 8.2 Containment Procedures

**P1 — Active Breach**:
1. Rotate all credentials immediately (JWT keys, DB passwords, external API keys)
2. Force-logout all active sessions (delete all refresh tokens in DB)
3. Enable emergency rate limiting (1 req/min all endpoints)
4. Take read-only snapshot of all databases for forensics
5. Notify affected users within 72 hours (GDPR requirement)

### 8.3 GDPR Breach Notification

If a breach affects EU user PII:
- Notify supervisory authority within 72 hours (Article 33)
- Notify affected individuals without undue delay if high risk (Article 34)
- Document the breach in the register of processing activities (Article 30)

---

## 9. Security Testing

| Test Type | Tool | Frequency |
|---|---|---|
| Dependency audit | pip-audit, pnpm audit | Every PR |
| Container CVE scan | Trivy | Every Docker build |
| SAST (static analysis) | Bandit (Python), ESLint security plugin | Every PR |
| API fuzzing | Schemathesis (OpenAPI-based) | Weekly |
| DAST | OWASP ZAP | Monthly |
| Penetration test | External vendor | Annually |
| MFA test | Manual | Before each major release |

---

## 10. Compliance Checklist

- [ ] GDPR Article 13/14: Privacy notice published and accessible
- [ ] GDPR Article 15: User data export endpoint implemented
- [ ] GDPR Article 17: Account deletion with PII purge within 30 days
- [ ] GDPR Article 25: Privacy by design (data minimization applied)
- [ ] GDPR Article 32: Technical and organizational security measures documented (this document)
- [ ] CAN-SPAM: Unsubscribe link in all emails, physical address in footer
- [ ] CASL: Express consent for Canadian users before sending marketing emails
- [ ] Financial disclaimer on every recommendation screen and notification
- [ ] Terms of Service requires user acknowledgment that recommendations are not financial advice
