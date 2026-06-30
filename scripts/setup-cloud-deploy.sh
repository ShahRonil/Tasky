#!/usr/bin/env bash
# One-time GCP setup for Tasky + Cloud Deploy
# Docs: https://docs.cloud.google.com/deploy/docs
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-central1}"
DB_PASSWORD="${DB_PASSWORD:-$(openssl rand -base64 24)}"

echo "==> Project: $PROJECT_ID | Region: $REGION"

echo "==> Enabling APIs..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  clouddeploy.googleapis.com \
  sqladmin.googleapis.com \
  cloudtasks.googleapis.com \
  cloudscheduler.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  --project="$PROJECT_ID"

echo "==> Granting Cloud Build permissions for Cloud Deploy..."
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
CB_SA="${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com"
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${CB_SA}" \
  --role="roles/clouddeploy.releaser" --quiet
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${CB_SA}" \
  --role="roles/run.admin" --quiet
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${CB_SA}" \
  --role="roles/iam.serviceAccountUser" --quiet

echo "==> Creating Secret Manager secrets..."
if [ -n "${GEMINI_API_KEY:-}" ]; then
  echo -n "$GEMINI_API_KEY" | gcloud secrets create gemini-api-key \
    --data-file=- --project="$PROJECT_ID" 2>/dev/null || \
  echo -n "$GEMINI_API_KEY" | gcloud secrets versions add gemini-api-key \
    --data-file=- --project="$PROJECT_ID"
else
  echo "WARN: Set GEMINI_API_KEY env var to store your Gemini key in Secret Manager"
fi

echo "==> Creating Cloud SQL instance (tasky-db)..."
gcloud sql instances create tasky-db \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region="$REGION" \
  --project="$PROJECT_ID" 2>/dev/null || echo "Cloud SQL instance tasky-db already exists"

gcloud sql databases create tasky \
  --instance=tasky-db \
  --project="$PROJECT_ID" 2>/dev/null || true

gcloud sql users create tasky \
  --instance=tasky-db \
  --password="$DB_PASSWORD" \
  --project="$PROJECT_ID" 2>/dev/null || \
gcloud sql users set-password tasky \
  --instance=tasky-db \
  --password="$DB_PASSWORD" \
  --project="$PROJECT_ID"

DATABASE_URL="postgresql+asyncpg://tasky:${DB_PASSWORD}@/tasky?host=/cloudsql/${PROJECT_ID}:${REGION}:tasky-db"
echo -n "$DATABASE_URL" | gcloud secrets create tasky-database-url \
  --data-file=- --project="$PROJECT_ID" 2>/dev/null || \
echo -n "$DATABASE_URL" | gcloud secrets versions add tasky-database-url \
  --data-file=- --project="$PROJECT_ID"

echo "==> Creating Cloud Tasks queue..."
gcloud tasks queues create nudge-queue \
  --location="$REGION" \
  --project="$PROJECT_ID" 2>/dev/null || true

echo "==> Registering Cloud Deploy pipeline and target..."
TMP=$(mktemp)
sed "s/PROJECT_ID/$PROJECT_ID/g;s/REGION/$REGION/g" clouddeploy.yaml > "$TMP"
gcloud deploy apply --file="$TMP" --region="$REGION" --project="$PROJECT_ID"
rm "$TMP"

echo "==> Granting Cloud Run access to secrets..."
RUN_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
for SECRET in gemini-api-key tasky-database-url; do
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:${RUN_SA}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="$PROJECT_ID" --quiet 2>/dev/null || true
done

echo "==> Setup complete."
echo ""
echo "Next: deploy with Cloud Build + Cloud Deploy:"
echo "  gcloud builds submit --config=cloudbuild.yaml --project=$PROJECT_ID"
echo ""
echo "Save DB password (shown once): $DB_PASSWORD"
