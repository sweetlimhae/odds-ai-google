#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${1:-}"
REGION="${2:-asia-northeast3}"
SERVICE="odds-ai-pro"

if [ -z "$PROJECT_ID" ]; then
  echo "사용법: ./deploy_cloud_run.sh YOUR_PROJECT_ID [REGION]"
  exit 1
fi

gcloud config set project "$PROJECT_ID"

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com

if ! gcloud artifacts repositories describe odds-ai \
  --location="$REGION" >/dev/null 2>&1; then
  gcloud artifacts repositories create odds-ai \
    --repository-format=docker \
    --location="$REGION" \
    --description="Odds AI Pro images"
fi

gcloud builds submit \
  --tag="$REGION-docker.pkg.dev/$PROJECT_ID/odds-ai/odds-ai-pro:latest"

gcloud run deploy "$SERVICE" \
  --image="$REGION-docker.pkg.dev/$PROJECT_ID/odds-ai/odds-ai-pro:latest" \
  --region="$REGION" \
  --platform=managed \
  --allow-unauthenticated \
  --memory=1Gi \
  --cpu=1 \
  --concurrency=1 \
  --timeout=900 \
  --max-instances=1 \
  --min-instances=0

echo "배포 완료"
gcloud run services describe "$SERVICE" \
  --region="$REGION" \
  --format="value(status.url)"
