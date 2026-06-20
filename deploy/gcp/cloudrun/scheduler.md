# Cloud Scheduler — daily analysis triggers (Cloud Run option)

One scheduler job per timezone window calls the API's authenticated internal
dispatch endpoint at local 08:00. The API then enqueues one Cloud Task per due
user. (Per-user exact times are honored by the dispatch logic, which selects
users whose configured `schedule_time` falls in the current 15-min window.)

```bash
# Example: India (Asia/Kolkata) — fires every 15 min during the morning window;
# dispatch picks the users actually due in each slot.
gcloud scheduler jobs create http analysis-dispatch-ist \
  --location "$REGION" \
  --schedule "*/15 0-4 * * 1-5" \   # cron in the job's timezone
  --time-zone "Asia/Kolkata" \
  --uri "https://market-analyser-api-XXXX.run.app/internal/dispatch" \
  --http-method POST \
  --oidc-service-account-email "market-analyser-scheduler@PROJECT_ID.iam.gserviceaccount.com" \
  --oidc-token-audience "https://market-analyser-api-XXXX.run.app" \
  --message-body '{"window":"morning"}'

# Repeat per supported timezone (America/New_York, Europe/London, ...).
```

The dispatch endpoint:
- Authenticates the OIDC token (Cloud Scheduler service account).
- Selects users due in the current slot per their `schedule_time` + timezone.
- Enqueues a Cloud Task per user to the **worker** service (`/run`), which
  executes `run_analysis`.

Cloud Tasks queue (created by Terraform):

```bash
gcloud tasks queues create analysis-runs \
  --location "$REGION" \
  --max-concurrent-dispatches 50 \
  --max-attempts 3
```
