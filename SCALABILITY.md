# Scalability & Concurrency Design

**Version**: 1.0
**Date**: 2026-06-18

How the application serves **many concurrent users** and **scales on demand**.
This complements [ARCHITECTURE.md](ARCHITECTURE.md) and [MCP_DESIGN.md](MCP_DESIGN.md).

---

## 1. Principles

1. **Stateless services** — the API, MCP server, and Celery workers hold no
   per-user state in memory. All state lives in PostgreSQL/TimescaleDB, Redis,
   and MongoDB. Any replica can serve any request, so we scale by adding
   replicas.
2. **Async I/O everywhere** — FastAPI + SQLAlchemy async + `asyncio.to_thread`
   for blocking SDKs (yfinance). One process handles thousands of concurrent
   connections without thread-per-request overhead.
3. **Work is distributed, not done inline** — the heavy daily analysis runs in
   Celery workers, never in the request path. The API stays fast under load.
4. **Bounded external load** — write-through cache + store means N users asking
   for the same symbol cause at most one provider call per cache window.
5. **Idempotency** — OHLCV upserts use composite-PK `ON CONFLICT`, so concurrent
   writers for the same ticker converge without corruption or duplicates.

---

## 2. Concurrent Multi-User Access

### 2.1 Request path (API)

```
Client ─► Nginx (LB) ─► FastAPI replica (1..N) ─► async DB pool / Redis
```

- **Connection pooling** — each API replica owns a SQLAlchemy async pool
  (`DB_POOL_SIZE=20`, `max_overflow=10`). In production, **PgBouncer** sits in
  front of PostgreSQL (transaction pooling) so hundreds of replicas share a
  bounded set of real DB connections.
- **Per-request sessions** — `get_db` yields a fresh session per request and
  commits/rolls back at the end; sessions are never shared across requests or
  coroutines.
- **Stateless auth** — JWT access tokens are verified with the public key in-
  process (no DB hit for verification); refresh tokens rotate in Postgres. No
  server-side session affinity needed → any replica serves any user.
- **Per-user rate limiting** — Redis fixed-window counters keyed by user/IP
  (`app/core/rate_limit.py`) protect shared resources fairly across tenants.

### 2.2 Real-time (WebSocket)

- WebSocket fan-out uses **Redis Pub/Sub** as the backplane, so a notification
  published by a worker reaches the user regardless of which API replica holds
  their socket. Each replica handles ~5,000 sockets (REQ-PERF-006); scale out
  for more.

### 2.3 Analysis pipeline (per user, concurrently)

- Each user/exchange analysis is an **independent Celery task** with its own MCP
  client session and Anthropic client (`run_analysis`). No shared mutable state
  between runs → thousands can run in parallel across the worker fleet.
- The 8 AM "thundering herd" is smoothed by **jittered scheduling** and
  **deduplication**: users on the same exchange share the underlying market-data
  fetch (write-through store), so the universe is pulled once and reused.

---

## 3. Demand-Based Autoscaling

### 3.1 What scales, and on what signal

| Tier | Scale signal | Mechanism |
|---|---|---|
| API (FastAPI) | CPU > 65% or req/s | K8s HPA / ECS target tracking |
| Celery workers | **Queue depth** (broker backlog) | KEDA `redis` scaler / custom HPA metric |
| MCP server (HTTP mode) | CPU / concurrent sessions | HPA (stateless) |
| WebSocket gateway | Active connections | HPA on connection count |
| PostgreSQL | Read load | Read replicas + PgBouncer |
| TimescaleDB | Storage/age | Native compression + retention policies |
| Redis | Memory / ops | Redis Cluster (sharded) |

### 3.2 Worker autoscaling (the important one)

The daily run creates a burst of tasks. We scale workers on **broker queue
depth** so capacity tracks actual backlog:

```yaml
# KEDA ScaledObject (excerpt) — scale Celery workers on Redis list length
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: analysis-worker-scaler
spec:
  scaleTargetRef:
    name: celery-worker
  minReplicaCount: 2
  maxReplicaCount: 50
  cooldownPeriod: 120
  triggers:
    - type: redis
      metadata:
        address: redis:6379
        listName: celery            # broker queue
        listLength: "20"            # ~20 queued tasks per worker → scale up
```

- **Scale to baseline** (not zero) so the 8 AM run starts warm.
- **Pre-warm** before peak windows via a scheduled scale-up (e.g. 07:45 across
  active timezones).
- **Bounded concurrency per worker** (`--concurrency=4`) keeps each worker's
  Claude API usage and DB connections predictable.

### 3.3 API autoscaling

```yaml
# Kubernetes HPA (excerpt)
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: backend-api
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target: { type: Utilization, averageUtilization: 65 }
    - type: Pods
      pods:
        metric: { name: http_requests_per_second }
        target: { type: AverageValue, averageValue: "200" }
```

---

## 4. Protecting Shared Resources Under Load

- **External API budgets** — circuit breakers + per-provider rate budgets
  (REQ-INT-001/003). On breaker open, fail over to the secondary provider.
- **Claude token budget** — `PER_PIPELINE_TOKEN_BUDGET` and `DAILY_TOKEN_BUDGET`
  caps; runs that exceed are truncated to the structured-prediction stage and
  flagged `degraded`.
- **Backpressure** — Celery `task_acks_late` + bounded prefetch; if workers are
  saturated, tasks queue rather than overwhelm DB/Claude.
- **Graceful degradation** — cache-served data with a "stale/degraded" flag when
  providers are slow, instead of failing the user's whole run.

---

## 5. Data Layer Scaling

- **TimescaleDB hypertables** partition OHLCV by time (chunks); compression on
  chunks > 30 days cuts storage ~10×; retention policy drops intraday data past
  90 days. Range queries hit only relevant chunks → fast at scale.
- **PostgreSQL read replicas** serve dashboard reads; writes go to primary.
  PgBouncer multiplexes connections.
- **Redis Cluster** shards cache/rate-limit keys; Pub/Sub for WS fan-out.
- **MongoDB** sharded by `user_id` (or `exchange`) for analysis documents.

---

## 6. Capacity Targets (from REQUIREMENTS.md)

| Metric | Target |
|---|---|
| Concurrent users | 10,000 (REQ-PERF-004) |
| Concurrent analysis runs | 1,000 simultaneously (REQ-PERF-005) |
| WS subscribers per node | 5,000 (REQ-PERF-006) |
| API P95 read latency | ≤ 200 ms (REQ-PERF-001) |
| Pipeline SLA | ≤ 20 min from schedule (REQ-ANALYSIS-007) |
| Uptime | 99.5% monthly, ≥2 replicas of every critical service |

---

## 7. Load & Soak Testing

- **k6 / Locust** scenarios: login storm, dashboard read fan-out, 8 AM burst
  simulation (1,000 concurrent analysis enqueues).
- Validate HPA/KEDA reaction time, DB pool saturation, cache hit ratio, and
  Claude token spend per run before each release.
