#!/usr/bin/env bash
# Deploy Tasky via Cloud Build -> Cloud Deploy -> Cloud Run
# https://docs.cloud.google.com/deploy/docs
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-central1}"

echo "==> Building and releasing via Cloud Deploy..."
gcloud builds submit \
  --config=cloudbuild.yaml \
  --substitutions=_REGION="$REGION" \
  --project="$PROJECT_ID"

echo "==> Waiting for release to complete..."
sleep 15

SERVICE_URL=$(gcloud run services describe tasky \
  --region="$REGION" \
  --project="$PROJECT_ID" \
  --format='value(status.url)' 2>/dev/null || echo "")

if [ -n "$SERVICE_URL" ]; then
  echo "==> Configuring 6 AM daily brief scheduler..."
  gcloud scheduler jobs create http daily-brief-trigger \
    --location="$REGION" \
    --schedule="0 6 * * *" \
    --uri="${SERVICE_URL}/api/daily-brief?user_id=SYSTEM" \
    --http-method=POST \
    --project="$PROJECT_ID" 2>/dev/null || \
  gcloud scheduler jobs update http daily-brief-trigger \
    --location="$REGION" \
    --schedule="0 6 * * *" \
    --uri="${SERVICE_URL}/api/daily-brief?user_id=SYSTEM" \
    --http-method=POST \
    --project="$PROJECT_ID"

  # Update SERVICE_URL secret for Cloud Tasks nudges
  gcloud run services update tasky \
    --region="$REGION" \
    --update-env-vars="SERVICE_URL=${SERVICE_URL}" \
    --project="$PROJECT_ID" 2>/dev/null || true

  echo ""
  echo "Tasky deployed: $SERVICE_URL"
  echo "Health check:   ${SERVICE_URL}/health"
  echo "API docs:       ${SERVICE_URL}/docs"
else
  echo "Release submitted. Check status:"
  echo "  gcloud deploy releases list --delivery-pipeline=tasky-pipeline --region=$REGION"
fi
