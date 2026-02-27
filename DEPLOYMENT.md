# 🚀 Deployment Guide — Agentic Creative Director

This guide covers **local development setup**, **Google Cloud configuration**, and **production deployment** to Cloud Run with CI/CD, Secret Manager, and Cloud Storage.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Install Google Cloud SDK](#2-install-google-cloud-sdk)
3. [GCP Project Setup](#3-gcp-project-setup)
4. [Region Selection Guide](#4-region-selection-guide)
5. [Enable Required APIs](#5-enable-required-apis)
6. [Environment Configuration](#6-environment-configuration)
7. [Cloud Storage Setup](#7-cloud-storage-setup)
8. [Secret Manager](#8-secret-manager)
9. [Local Development](#9-local-development)
10. [Production Deployment](#10-production-deployment)
11. [Cloud Build CI/CD](#11-cloud-build-cicd)
12. [Cloud Run Configuration](#12-cloud-run-configuration)
13. [Custom Domain & SSL](#13-custom-domain--ssl)
14. [Monitoring & Logging](#14-monitoring--logging)
15. [Cost Optimization](#15-cost-optimization)
16. [Troubleshooting](#16-troubleshooting)

---

## 1. Prerequisites

| Tool | Version | Purpose | Install |
|------|---------|---------|---------|
| `gcloud` CLI | Latest | GCP management | [Section 2](#2-install-google-cloud-sdk) |
| Python | 3.11+ | Backend | `sudo apt install python3` (Ubuntu) / `brew install python` (macOS) |
| Node.js | 18+ | Frontend | `sudo apt install nodejs npm` (Ubuntu) / `brew install node` (macOS) |
| Docker | 24+ | Container builds | [docker.com/get-docker](https://docs.docker.com/get-docker/) |
| FFmpeg | 6+ | Video processing | `sudo apt install ffmpeg` (Ubuntu) / `brew install ffmpeg` (macOS) |
| Git | 2.0+ | Source control | `sudo apt install git` (Ubuntu) / `brew install git` (macOS) |

### Quick Prerequisites Install

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv nodejs npm ffmpeg git curl
```

**macOS (Homebrew):**
```bash
brew install python node ffmpeg git
```

---

## 2. Install Google Cloud SDK

### Ubuntu/Debian

**Option A — Official installer (recommended):**
```bash
# Download and install
curl https://sdk.cloud.google.com | bash

# When prompted:
# 1. Press Enter to accept default install directory (/home/<user>)
# 2. Type 'n' for anonymous usage stats
# 3. Type 'Y' to modify PATH
# 4. Press Enter to accept default shell profile

# Reload shell
source ~/.bashrc   # or source ~/.zshrc if using zsh

# Verify
gcloud --version
```

**Option B — APT package:**
```bash
# Add Google Cloud APT repo
echo "deb [signed-by=/usr/share/keyrings/cloud.google.asc] https://packages.cloud.google.com/apt cloud-sdk main" | \
  sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list

curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | \
  sudo tee /usr/share/keyrings/cloud.google.asc

sudo apt update && sudo apt install -y google-cloud-cli
```

**Option C — Snap:**
```bash
sudo snap install google-cloud-cli --classic
```

### macOS

```bash
# Homebrew
brew install --cask google-cloud-sdk

# OR download manually
curl https://sdk.cloud.google.com | bash
source ~/.zshrc
```

### Verify Installation

```bash
gcloud --version
# Google Cloud SDK 4xx.x.x
```

---

## 3. GCP Project Setup

### Initialize gcloud

```bash
gcloud init
```

When prompted:
1. **Sign in** — Select `Y`, browser opens for OAuth
2. **Select project** — Pick your project (e.g., `creative-agent-director`)
3. **Default region** — You can skip this for now (we'll set it explicitly)

### Set Project Variable

```bash
# Replace with your actual project ID
export PROJECT_ID="creative-agent-director"
gcloud config set project $PROJECT_ID
```

### Application Default Credentials (for local development)

This creates OAuth credentials that the Python backend uses automatically — no service account JSON needed:

```bash
gcloud auth application-default login
```

A browser window opens for OAuth. After authorizing, credentials are saved to:
- **Linux:** `~/.config/gcloud/application_default_credentials.json`
- **macOS:** `~/.config/gcloud/application_default_credentials.json`

> **Note:** You do NOT need to set `GOOGLE_APPLICATION_CREDENTIALS` in `.env` when using Application Default Credentials. The Google Cloud libraries find them automatically.

---

## 4. Region Selection Guide

### Choosing the Right Region

The app uses **two different regions** for different purposes:

| Purpose | Recommended Region | Why |
|---------|-------------------|-----|
| **Vertex AI models** (Imagen 3, Veo 3.1, Gemini) | `us-central1` | Most AI models are only available here |
| **Cloud Run deployment** (your server) | Closest to your users | Lower latency |
| **Cloud Storage** (assets) | Same as Cloud Run | Faster asset access |

### Region by Location

| Your Location | Cloud Run Region | Vertex AI Region |
|--------------|-----------------|-----------------|
| **India** | `asia-south1` (Mumbai) | `us-central1` |
| **Southeast Asia** | `asia-southeast1` (Singapore) | `us-central1` |
| **US** | `us-central1` | `us-central1` |
| **Europe** | `europe-west1` (Belgium) | `us-central1` |

### Configuration

```bash
# Set Cloud Run / Compute default region (choose closest to you)
# For India:
gcloud config set compute/region asia-south1

# For US:
# gcloud config set compute/region us-central1

# IMPORTANT: In your .env, keep GCP_REGION=us-central1 for Vertex AI
# The Vertex AI API calls (Imagen, Veo, Gemini) need this region
```

> ⚠️ **Key insight:** Your `.env` file's `GCP_REGION` is used specifically for **Vertex AI model API calls**, not for where your server runs. Imagen 3 and Veo 3.1 are currently only available in `us-central1`.

---

## 5. Enable Required APIs

```bash
# Enable all required Google Cloud APIs
gcloud services enable \
  aiplatform.googleapis.com \
  storage.googleapis.com \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com \
  cloudtrace.googleapis.com \
  logging.googleapis.com \
  artifactregistry.googleapis.com \
  --project=$PROJECT_ID

# Verify enabled APIs
gcloud services list --enabled --project=$PROJECT_ID | grep -E "(aiplatform|storage|run|cloudbuild|secretmanager|cloudtrace)"
```

### Grant Cloud Build Permissions

```bash
# Get project number
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')

# Allow Cloud Build to deploy to Cloud Run
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com" \
  --role="roles/run.admin"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com" \
  --role="roles/iam.serviceAccountUser"
```

---

## 6. Environment Configuration

### Create `.env` from Template

```bash
cp .env.example .env
```

### Required Configuration

Edit `.env` and set these critical values:

```bash
# ============================================================
# REQUIRED — Must be set for the app to work
# ============================================================

# Your Gemini API key (get from https://aistudio.google.com/apikey)
GEMINI_API_KEY=AIzaSy...your-key-here

# GCP Project (must match gcloud config)
GCP_PROJECT_ID=creative-agent-director

# Region for Vertex AI API calls (keep us-central1 for model availability)
GCP_REGION=us-central1

# Cloud Storage bucket name
GCS_BUCKET=creative-director-assets
```

### Model Configuration

All models default to Gemini/Google. Override per-capability if needed:

```bash
# Per-Capability Models (these are the defaults — only change if needed)
MODEL_PROVIDER=gemini                   # Primary: gemini | openai | local
MODEL_DIRECTOR=gemini-2.5-pro          # LLM for orchestration
MODEL_SCRIPT=gemini-2.5-pro            # LLM for script generation
MODEL_IMAGE=imagen-3.0-generate-002    # Image generation (Vertex AI)
MODEL_VIDEO=veo-3.1                    # Video generation (Vertex AI)
MODEL_TTS=gemini-2.5-flash-tts         # Text-to-speech
MODEL_VISION=gemini-2.5-flash          # Vision/analysis
```

### Feature Flags

```bash
ENABLE_FEEDBACK_LOOP=true       # HITL feedback system
ENABLE_SELF_LEARNING=true       # Learn from user rejections
ENABLE_COST_CONFIRMATION=true   # Confirm before expensive Veo calls ($0.40/sec)
ENABLE_LOCAL_LLM=false          # Set true for offline dev with Ollama
```

### Common Pitfalls

| Issue | Fix |
|-------|-----|
| `GEMINI_API_KEY` has leading/trailing spaces | Remove whitespace: `GEMINI_API_KEY=AIza...` (no spaces around `=`) |
| `GCP_PROJECT_ID` is `your-project-id` | Replace with actual project ID |
| Comments on same line as value | OK in bash, the app's dotenv parser handles this |
| Video generation fails | Ensure `GCP_PROJECT_ID` is set — Veo 3.1 requires Vertex AI |

---

## 7. Cloud Storage Setup

### Create Bucket

```bash
# For users in India — create bucket in Asia for lower latency
gcloud storage buckets create gs://creative-director-assets \
  --location=asia-south1 \
  --uniform-bucket-level-access \
  --project=$PROJECT_ID

# For US users:
# gcloud storage buckets create gs://creative-director-assets \
#   --location=us-central1 \
#   --uniform-bucket-level-access \
#   --project=$PROJECT_ID
```

### Set Lifecycle Policy (auto-delete after 30 days)

```bash
cat > /tmp/lifecycle.json << 'EOF'
{
  "lifecycle": {
    "rule": [
      {
        "action": {"type": "Delete"},
        "condition": {"age": 30}
      }
    ]
  }
}
EOF
gsutil lifecycle set /tmp/lifecycle.json gs://creative-director-assets
```

### Set CORS for Frontend Access

```bash
cat > /tmp/cors.json << 'EOF'
[
  {
    "origin": ["*"],
    "method": ["GET", "HEAD"],
    "responseHeader": ["Content-Type"],
    "maxAgeSeconds": 3600
  }
]
EOF
gsutil cors set /tmp/cors.json gs://creative-director-assets
```

### Grant Service Account Access

```bash
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')

gsutil iam ch \
  serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com:objectAdmin \
  gs://creative-director-assets
```

---

## 8. Secret Manager

Store API keys in Secret Manager — **never in environment variables or code in production.**

```bash
# Store Gemini API key
echo -n "your-gemini-api-key" | \
  gcloud secrets create GEMINI_API_KEY --data-file=- --project=$PROJECT_ID

# Optional: OpenAI fallback key
echo -n "your-openai-key" | \
  gcloud secrets create OPENAI_API_KEY --data-file=- --project=$PROJECT_ID

# Grant Cloud Run access to secrets
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')

gcloud secrets add-iam-policy-binding GEMINI_API_KEY \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor" \
  --project=$PROJECT_ID
```

---

## 9. Local Development

### Backend

```bash
cd backend

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run with hot reload
uvicorn app.main:app --reload --port 8000
```

Backend starts at `http://localhost:8000`
- Health check: `http://localhost:8000/health`
- WebSocket: `ws://localhost:8000/ws/story`
- API docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

Frontend starts at `http://localhost:3000`

### Standalone HTML Test (no Node.js required)

If Node.js is not available, open the standalone test page directly:

```bash
# Open in Chrome (the backend must be running on port 8000)
google-chrome frontend/test-standalone.html
# OR
xdg-open frontend/test-standalone.html
```

### Docker Compose (full stack)

```bash
# Start both services
docker compose up --build

# View logs
docker compose logs -f backend

# Stop
docker compose down
```

---

## 10. Production Deployment

### Backend

```bash
export PROJECT_ID="creative-agent-director"
export REGION="asia-south1"  # Change to your Cloud Run region
export BUCKET_NAME="creative-director-assets"

# Build and push
cd backend
docker build -t gcr.io/$PROJECT_ID/creative-director-backend:latest .
docker push gcr.io/$PROJECT_ID/creative-director-backend:latest

# Deploy to Cloud Run
gcloud run deploy creative-director-backend \
  --image=gcr.io/$PROJECT_ID/creative-director-backend:latest \
  --region=$REGION \
  --platform=managed \
  --allow-unauthenticated \
  --memory=2Gi \
  --cpu=2 \
  --timeout=300 \
  --concurrency=10 \
  --min-instances=0 \
  --max-instances=5 \
  --set-env-vars="APP_ENV=production,LOG_LEVEL=INFO,GCP_PROJECT_ID=$PROJECT_ID,GCP_REGION=us-central1,GCS_BUCKET=$BUCKET_NAME,MODEL_PROVIDER=gemini,ENABLE_COST_CONFIRMATION=true,ENABLE_FEEDBACK_LOOP=true,ENABLE_SELF_LEARNING=true,OTEL_EXPORTER=cloud_trace" \
  --set-secrets="GEMINI_API_KEY=GEMINI_API_KEY:latest"
```

### Frontend

```bash
cd frontend
docker build -t gcr.io/$PROJECT_ID/creative-director-frontend:latest .
docker push gcr.io/$PROJECT_ID/creative-director-frontend:latest

# Get backend URL
BACKEND_URL=$(gcloud run services describe creative-director-backend --region=$REGION --format='value(status.url)')

gcloud run deploy creative-director-frontend \
  --image=gcr.io/$PROJECT_ID/creative-director-frontend:latest \
  --region=$REGION \
  --platform=managed \
  --allow-unauthenticated \
  --memory=512Mi \
  --cpu=1 \
  --min-instances=0 \
  --max-instances=3 \
  --set-env-vars="NEXT_PUBLIC_API_URL=$BACKEND_URL,NEXT_PUBLIC_WS_URL=${BACKEND_URL/https/wss}"
```

---

## 11. Cloud Build CI/CD

The pipeline is defined in [`deploy/cloudbuild.yaml`](deploy/cloudbuild.yaml).

### Pipeline: Test → Build → Push → Deploy

```bash
# Connect GitHub repo
gcloud builds triggers create github \
  --repo-name="agent-director-cut" \
  --repo-owner="your-github-user" \
  --branch-pattern="^main$" \
  --build-config="deploy/cloudbuild.yaml" \
  --name="deploy-creative-director"

# Or trigger manually
gcloud builds submit . --config=deploy/cloudbuild.yaml
```

---

## 12. Cloud Run Configuration

### Recommended Settings

| Setting | Backend | Frontend |
|---------|---------|----------|
| **Memory** | 2 Gi | 512 Mi |
| **CPU** | 2 | 1 |
| **Timeout** | 300s | 60s |
| **Concurrency** | 10 | 80 |
| **Min Instances** | 0 (or 1 to avoid cold starts) | 0 |
| **Max Instances** | 5 | 3 |

### WebSocket Support

Cloud Run supports WebSocket natively. Enable session affinity:

```bash
gcloud run services update creative-director-backend \
  --region=$REGION \
  --session-affinity
```

---

## 13. Custom Domain & SSL

```bash
# Map frontend domain
gcloud run domain-mappings create \
  --service=creative-director-frontend \
  --domain=yourdomain.com \
  --region=$REGION

# Map backend API domain
gcloud run domain-mappings create \
  --service=creative-director-backend \
  --domain=api.yourdomain.com \
  --region=$REGION

# SSL is automatic via Google-managed certificates
```

---

## 14. Monitoring & Logging

### Cloud Trace

Distributed tracing enabled when `OTEL_EXPORTER=cloud_trace`.

```
https://console.cloud.google.com/traces/list?project=creative-agent-director
```

### Cloud Logging

Structured JSON logs via structlog. Useful queries:

```
# All errors
resource.type="cloud_run_revision" severity>=ERROR

# Specific session
jsonPayload.session_id="<session-id>"

# Slow requests
jsonPayload.duration_ms>1000
```

### Alerting

```bash
gcloud alpha monitoring policies create \
  --display-name="Creative Director Error Rate" \
  --condition-display-name="Error rate > 5%" \
  --condition-filter='metric.type="run.googleapis.com/request_count" AND resource.type="cloud_run_revision" AND metric.labels.response_code_class="5xx"' \
  --condition-threshold-value=5 \
  --condition-threshold-comparison=COMPARISON_GT \
  --duration=300s
```

---

## 15. Cost Optimization

### Model Costs (per story, ~4 scenes)

| API | Cost |
|-----|------|
| Gemini 2.5 Pro (script) | ~$0.02 |
| Imagen 3 (4 images) | ~$0.16 |
| Veo 3.1 (4 × 8s clips) | ~$2.00 |
| Gemini TTS (narration) | ~$0.01 |
| **Total** | **~$2.19** |

### Cost-Saving Tips

1. **`MIN_INSTANCES=0`** — Scale to zero when idle
2. **`ENABLE_COST_CONFIRMATION=true`** — Users confirm before Veo generation
3. **GCS lifecycle** — Auto-delete old assets after 30 days
4. **Gemini Flash for scripts** — `MODEL_SCRIPT=gemini-2.5-flash` (10x cheaper)
5. **Shorter clips** — `VEO_CLIP_DURATION=5` for budget-conscious usage

### Budget Alerts

```bash
gcloud billing budgets create \
  --billing-account=YOUR_BILLING_ACCOUNT \
  --display-name="Creative Director Monthly" \
  --budget-amount=100USD \
  --threshold-rules=percent=50 \
  --threshold-rules=percent=80 \
  --threshold-rules=percent=100
```

---

## 16. Troubleshooting

### Container Won't Start

```bash
gcloud run services logs read creative-director-backend --region=$REGION --limit=50

# Common issues:
# - Missing GEMINI_API_KEY → Add via --set-secrets
# - FFmpeg not found → Verify Dockerfile installs it
# - Port mismatch → Ensure CMD uses port 8000
```

### gcloud Command Not Found

```bash
# If installed via curl, reload PATH:
source ~/google-cloud-sdk/path.bash.inc

# If using snap:
sudo snap install google-cloud-cli --classic
```

### GEMINI_API_KEY Issues

```bash
# Test your key directly:
curl "https://generativelanguage.googleapis.com/v1beta/models?key=YOUR_KEY_HERE"

# Common issues:
# - Leading/trailing spaces in .env → Remove them
# - Key not enabled → Enable at https://aistudio.google.com/apikey
# - Quota exceeded → Check at https://console.cloud.google.com/apis/api/generativelanguage.googleapis.com/quotas
```

### WebSocket Disconnects

```bash
# Increase timeout
gcloud run services update creative-director-backend \
  --region=$REGION \
  --timeout=600

# Enable session affinity
gcloud run services update creative-director-backend \
  --region=$REGION \
  --session-affinity
```

### Video Generation Timeouts

Veo 3.1 can take 2–5 minutes per clip. Ensure:
- Cloud Run timeout ≥ 300s
- Client WebSocket doesn't timeout
- `VEO_CLIP_DURATION=8` (don't exceed 8s per clip)

### Storage Permission Errors

```bash
# Verify permissions
gsutil iam get gs://creative-director-assets

# Re-grant if needed
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
gsutil iam ch \
  serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com:objectAdmin \
  gs://creative-director-assets
```

### Local Docker Issues

```bash
# Rebuild after code changes
docker compose up --build

# View logs
docker compose logs -f backend

# Shell into container
docker compose exec backend bash
```

---

## Quick Reference

```bash
# ─── Local Dev ───
cd backend && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev

# ─── Deploy ───
gcloud run deploy creative-director-backend \
  --image=gcr.io/$PROJECT_ID/creative-director-backend:latest --region=$REGION

# ─── Check Status ───
gcloud run services describe creative-director-backend --region=$REGION --format='value(status.url)'

# ─── View Logs ───
gcloud run services logs read creative-director-backend --region=$REGION

# ─── CI/CD Build ───
gcloud builds submit . --config=deploy/cloudbuild.yaml

# ─── Scale to Zero (save money) ───
gcloud run services update creative-director-backend --region=$REGION --min-instances=0
```
