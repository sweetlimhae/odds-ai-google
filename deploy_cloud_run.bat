@echo off
set PROJECT_ID=%1
set REGION=%2
if "%PROJECT_ID%"=="" (
  echo 사용법: deploy_cloud_run.bat YOUR_PROJECT_ID [REGION]
  exit /b 1
)
if "%REGION%"=="" set REGION=asia-northeast3

gcloud config set project %PROJECT_ID%
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

gcloud artifacts repositories describe odds-ai --location=%REGION% >nul 2>&1
if errorlevel 1 (
  gcloud artifacts repositories create odds-ai --repository-format=docker --location=%REGION% --description="Odds AI Pro images"
)

gcloud builds submit --tag=%REGION%-docker.pkg.dev/%PROJECT_ID%/odds-ai/odds-ai-pro:latest

gcloud run deploy odds-ai-pro ^
  --image=%REGION%-docker.pkg.dev/%PROJECT_ID%/odds-ai/odds-ai-pro:latest ^
  --region=%REGION% ^
  --platform=managed ^
  --allow-unauthenticated ^
  --memory=1Gi ^
  --cpu=1 ^
  --concurrency=1 ^
  --timeout=900 ^
  --max-instances=1 ^
  --min-instances=0

gcloud run services describe odds-ai-pro --region=%REGION% --format="value(status.url)"
pause
