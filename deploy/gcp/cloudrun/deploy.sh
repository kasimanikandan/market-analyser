#!/usr/bin/env bash
# Deploy all market-analyser services to Cloud Run.
# Usage: PROJECT_ID=... REGION=... IMAGE_TAG=... ./deploy.sh
set -euo pipefail

: "${PROJECT_ID:?set PROJECT_ID}"
: "${REGION:=us-central1}"
: "${IMAGE_TAG:=latest}"

REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/market-analyser"
HERE="$(cd "$(dirname "$0")" && pwd)"
API_DOMAIN="https://api.market.nxtgen.digital"

echo "▶ Building & pushing backend image (${IMAGE_TAG})…"
gcloud builds submit ../../../backend \
  --tag "${REGISTRY}/backend:${IMAGE_TAG}" \
  --project "${PROJECT_ID}"

echo "▶ Building & pushing frontend-web image (${IMAGE_TAG})…"
# NEXT_PUBLIC_API_URL is baked into the Next.js bundle at build time via ARG.
gcloud builds submit ../../../frontend-web \
  --tag "${REGISTRY}/frontend-web:${IMAGE_TAG}" \
  --substitutions "_NEXT_PUBLIC_API_URL=${API_DOMAIN}" \
  --project "${PROJECT_ID}"

echo "▶ Running DB migrations as a one-shot Cloud Run job…"
gcloud run jobs deploy market-analyser-migrate \
  --image "${REGISTRY}/backend:${IMAGE_TAG}" \
  --region "${REGION}" --project "${PROJECT_ID}" \
  --command alembic --args "upgrade,head" \
  --set-secrets "DATABASE_URL=database-url:latest,SECRET_KEY=secret-key:latest" \
  --vpc-egress private-ranges-only --max-retries 1 --quiet
gcloud run jobs execute market-analyser-migrate --region "${REGION}" --wait --project "${PROJECT_ID}"

for svc in api worker web; do
  echo "▶ Deploying ${svc}…"
  sed -e "s/PROJECT_ID/${PROJECT_ID}/g" \
      -e "s/REGION/${REGION}/g" \
      -e "s/IMAGE_TAG/${IMAGE_TAG}/g" \
      "${HERE}/service.${svc}.yaml" > "/tmp/market-analyser-service.${svc}.rendered.yaml"
  gcloud run services replace "/tmp/market-analyser-service.${svc}.rendered.yaml" \
    --region "${REGION}" --project "${PROJECT_ID}"
done

echo "▶ Smoke-testing services…"
API_URL="$(gcloud run services describe market-analyser-api --region "${REGION}" \
  --project "${PROJECT_ID}" --format 'value(status.url)')"
curl -fsS "${API_URL}/health" && echo " ✓ api healthy"

echo "✅ market-analyser Cloud Run deploy complete."
