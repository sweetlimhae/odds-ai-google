# Odds AI Pro — Google Cloud Run 배포판

Render에서 발생한 메모리 부족과 연결 종료 문제를 피하기 위해 Google Cloud Run용으로 구성한 버전입니다.

## Cloud Run 설정

- 메모리: 1GiB
- CPU: 1
- 동시 요청: 1
- 요청 제한시간: 900초
- 최대 인스턴스: 1
- 최소 인스턴스: 0
- 기본 리전: 서울 `asia-northeast3`

최소 인스턴스를 0으로 두기 때문에 사용하지 않을 때는 인스턴스가 종료됩니다. 첫 접속은 다소 느릴 수 있습니다.

## 반드시 알아야 할 점

Cloud Run에는 무료 사용량이 있지만 Google Cloud 결제 계정 연결이 필요합니다. 무료 한도를 초과하면 비용이 발생할 수 있습니다. 비용 방지를 위해 이 프로젝트는 최대 인스턴스를 1개로 제한했습니다.

## 가장 쉬운 배포 방법 — Cloud Shell

### 1. Google Cloud 프로젝트 생성

Google Cloud Console에서 프로젝트를 만들고 결제 계정을 연결합니다.

### 2. Cloud Shell 열기

Console 오른쪽 위의 터미널 아이콘을 누릅니다.

### 3. 프로젝트 파일 업로드

이 ZIP을 압축 해제한 뒤 파일 전체를 Cloud Shell에 업로드합니다.

### 4. 명령 실행

```bash
chmod +x deploy_cloud_run.sh
./deploy_cloud_run.sh YOUR_PROJECT_ID
```

예:

```bash
./deploy_cloud_run.sh my-odds-project-123
```

완료되면 마지막 줄에 휴대폰으로 접속할 수 있는 URL이 표시됩니다.

## 소스에서 직접 한 줄 배포

Artifact Registry를 직접 사용하지 않고 소스에서 배포할 수도 있습니다.

```bash
gcloud run deploy odds-ai-pro \
  --source . \
  --region asia-northeast3 \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --concurrency 1 \
  --timeout 900 \
  --max-instances 1 \
  --min-instances 0
```

## GitHub 자동 배포

`cloudbuild.yaml`이 포함되어 있습니다. Google Cloud Build에서 GitHub 저장소 트리거를 연결하면 커밋할 때 자동으로 빌드·배포할 수 있습니다.

트리거를 만들기 전에 Artifact Registry 저장소를 생성합니다.

```bash
gcloud artifacts repositories create odds-ai \
  --repository-format=docker \
  --location=asia-northeast3
```

Cloud Build 트리거의 구성 파일로 `cloudbuild.yaml`을 지정합니다.

## 사용 안정성

- 처음에는 사진 2장으로 확인
- 정상 작동하면 5장, 이후 최대 10장
- 고해상도 캡처는 앱에서 최대 900×1800으로 축소
- OCR 요청은 한 번에 하나만 실행
- OCR 결과 숫자를 반드시 확인한 뒤 분석

## 로컬 실행

```bash
python -m pip install -r requirements.txt
python app.py
```

PC에는 Tesseract OCR이 설치되어 있어야 합니다.
