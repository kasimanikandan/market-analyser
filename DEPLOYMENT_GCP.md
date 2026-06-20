# GCP Deployment Design

**Version**: 1.0
**Date**: 2026-06-18

Two deployment options on Google Cloud, sharing the same managed data layer and
container images:

- **Option 1 — Cloud Run** (serverless, recommended to start): least ops, scales
  to demand automatically, pay-per-use.
- **Option 2 — GKE** (Kubernetes): maximum control, fine-grained autoscaling
  (HPA + KEDA), best for high steady volume and self-hosted components.

Both build from the same [backend/Dockerfile](backend/Dockerfile) and frontend
images and read secrets from **Secret Manager**.

---

## 1. Service → GCP mapping (shared by both options)

| Component | GCP service | Notes |
|---|---|---|
| Container images | **Artifact Registry** | `…-docker.pkg.dev/$PROJECT/market-analyser/*` |
| Secrets / API keys | **Secret Manager** | Claude key, JWT keys, DB creds, FCM, SendGrid |
| Relational (users, settings, recs) | **Cloud SQL for PostgreSQL 16** | HA, automated backups, PITR |
| Time-series (OHLCV) | **Timescale Cloud on GCP** *(managed)* or self-hosted TimescaleDB on GKE | Cloud SQL has no TimescaleDB ext — see §4 |
| Cache / queue / rate-limit | **Memorystore for Redis** (HA tier) | broker + cache + WS pub/sub |
| Document store (AI docs, news) | **MongoDB Atlas on GCP** | or Firestore if you prefer GCP-native |
| Object storage (reports, exports) | **Cloud Storage (GCS)** | signed URLs |
| Scheduled triggers | **Cloud Scheduler** | fires the daily analysis fan-out |
| Async fan-out (Cloud Run path) | **Cloud Tasks** / **Pub/Sub** | per-user analysis tasks |
| DNS / TLS / CDN | **Cloud Load Balancing + Managed Certs + Cloud CDN** | |
| Observability | **Cloud Logging, Cloud Monitoring, Cloud Trace** | structlog JSON ingested natively |
| CI/CD | **Cloud Build** (+ GitHub Actions) | build → push → deploy |
| WAF / DDoS | **Cloud Armor** | on the external LB |

---

## 2. Option 1 — Cloud Run

```
                       Cloud Load Balancer + Cloud Armor + Managed TLS
                                        │
            ┌───────────────────────────┼───────────────────────────┐
            │                           │                           │
   Cloud Run: web (Next.js)    Cloud Run: api (FastAPI)    Cloud Run: ws (FastAPI/WS)
                                        │                           │
                                        │  enqueue                  │ pub/sub
                                        ▼                           ▼
                              Cloud Tasks / Pub/Sub  ───►  Cloud Run: worker
                                        ▲                    (analysis pipeline +
                              Cloud Scheduler (08:00          in-process MCP server,
                              per-timezone fan-out)           min-instances ≥ 1)
                                        │
   ┌──────────────┬─────────────────────┼───────────────┬─────────────────┐
   ▼              ▼                     ▼               ▼                 ▼
 Cloud SQL    Memorystore         Timescale Cloud   MongoDB Atlas      GCS
 (Postgres)   (Redis)             (OHLCV)           (AI docs)          (reports)
```

### How the daily run works on Cloud Run
1. **Cloud Scheduler** jobs (one per active timezone/exchange window) hit an
   authenticated `/internal/dispatch` endpoint on the **api** service at the
   configured local 08:00.
2. The api enqueues one **Cloud Task** (or Pub/Sub message) per due user.
3. The **worker** Cloud Run service receives each task over HTTP push,
   runs `run_analysis` (which spawns the **MCP server in-process over stdio**),
   persists results, and dispatches notifications.
4. Cloud Run **auto-scales the worker** on request concurrency; `max-instances`
   caps cost, `min-instances=1` keeps it warm for the morning burst.

> The MCP server does **not** need its own Cloud Run service in this option — the
> worker launches it as a subprocess per run (stdio transport). Simple and
> serverless-friendly.

### Key Cloud Run settings
- API: `--cpu=1 --memory=512Mi --concurrency=80 --min-instances=2 --max-instances=30`
- Worker: `--cpu=2 --memory=2Gi --concurrency=4 --min-instances=1 --max-instances=50`,
  `--no-cpu-throttling` (CPU always allocated so long Claude calls aren't paused).
- All services use a dedicated **service account** with least-privilege IAM and
  **Direct VPC egress** to reach Memorystore/Cloud SQL privately.
- Secrets mounted via `--set-secrets` from Secret Manager (never in env files).

Manifests + deploy script: [deploy/gcp/cloudrun/](deploy/gcp/cloudrun/).

---

## 3. Option 2 — GKE (Kubernetes)

```
        Cloud LB / Ingress (GCE) + Cloud Armor + Managed Cert
                                │
                       ┌────────┴─────────┐
                       │   GKE cluster     │  (Autopilot or Standard)
                       │                   │
   Deployment: web ────┤                   ├──── Deployment: api  (HPA: CPU/req)
   Deployment: ws  ────┤                   ├──── Deployment: mcp-server (HTTP, HPA)
                       │                   │
   Deployment: celery-worker (KEDA → scales on Redis queue depth)
   Deployment: celery-beat   (1 replica, leader-elected)
                       │
   ExternalSecrets ◄── Secret Manager      ServiceAccount ◄── Workload Identity
                       └─────────┬─────────┘
   ┌──────────────┬─────────────┼───────────────┬──────────────┐
   ▼              ▼             ▼               ▼              ▼
 Cloud SQL    Memorystore   TimescaleDB      MongoDB Atlas    GCS
 (Postgres)   (Redis)       (StatefulSet     (AI docs)
                            or Timescale Cloud)
```

### Why GKE
- **KEDA** scales Celery workers on **broker queue depth** (see
  [SCALABILITY.md](SCALABILITY.md) §3.2) — precise burst handling at 08:00.
- **HPA** scales api/ws/mcp on CPU + custom metrics.
- The **MCP server runs as its own Deployment** (streamable-HTTP transport),
  letting the worker fleet share a horizontally-scaled MCP tier and reuse warm
  DB connections.
- Can **self-host TimescaleDB** (StatefulSet + PD-SSD) if you don't want a 3rd-
  party managed time-series DB.

### Cluster choice
- **Autopilot** (recommended): Google manages nodes; you pay per pod resource.
- **Standard**: more control (GPU, custom node pools) if needed later.
- **Workload Identity** binds k8s service accounts to GCP IAM — no key files.

Manifests: [deploy/gcp/gke/](deploy/gcp/gke/) (kustomize base + overlays).

---

## 4. The TimescaleDB decision on GCP

Cloud SQL for PostgreSQL does **not** support the TimescaleDB extension. Choose
one (the app code is unchanged — `ohlcv_bars` is a normal table that *becomes* a
hypertable only if the extension exists):

| Approach | Pros | Cons |
|---|---|---|
| **Timescale Cloud on GCP** (managed) | Real hypertables, compression, zero ops | 3rd-party vendor/billing |
| **Self-host TimescaleDB on GKE** (StatefulSet) | Full control, in-cluster | You operate it (backups, HA) |
| **AlloyDB for PostgreSQL** | GCP-native, columnar engine, fast analytics | No Timescale API; use native partitioning |
| **Cloud SQL + native partitioning** | Simplest, fully managed | Manual range partitions, no compression |

The migration guards `create_hypertable` behind an extension check, so the same
schema runs on plain Cloud SQL (partitioned) or any Timescale-enabled target.
**Recommendation:** start on **Cloud SQL + monthly range partitions** (simplest),
move OHLCV to **Timescale Cloud** when data volume justifies compression.

---

## 5. Networking & security

- All data stores are **private** (Private Service Connect / private IP); no
  public database endpoints.
- Cloud Run uses **Direct VPC egress**; GKE pods reach services over the VPC.
- **Cloud Armor** WAF on the LB (OWASP rules, rate limiting, geo controls).
- **Secret Manager** for every credential; rotation via scheduled jobs.
- **IAM least privilege** per service account; **Workload Identity** on GKE.
- TLS 1.3 via Google-managed certificates; HTTPS-only, HSTS (already set in app).

---

## 6. CI/CD

[cloudbuild.yaml](cloudbuild.yaml) (triggered by GitHub Actions or Cloud Build
triggers):

1. Lint + **run the dockerized test suite** (`docker-compose.test.yml`).
2. Build & push images to Artifact Registry (tagged with commit SHA).
3. Run DB migrations (`alembic upgrade head`) as a one-shot job.
4. Deploy:
   - **Cloud Run**: `gcloud run deploy` per service (or `gcloud run services replace`).
   - **GKE**: `kubectl apply -k deploy/gcp/gke/overlays/prod` (image tag patched).
5. Smoke-test `/health` and `/ready`; auto-rollback on failure.

---

## 7. Cost & scaling posture

| | Cloud Run | GKE |
|---|---|---|
| Idle cost | Near-zero (scale to min) | Node/pod baseline always on |
| Burst (08:00) | Auto, per-request | KEDA/HPA, queue-driven |
| Ops burden | Lowest | Higher |
| Best for | Launch → moderate scale | High steady volume, custom infra |

Start on **Cloud Run**; graduate the worker/MCP tiers to **GKE** if sustained
volume makes always-on nodes cheaper than per-request billing. Images and data
layer are identical, so switching is a deploy-target change, not a rewrite.
