<p align="center">
  <h1 align="center">🎬 Agentic Creative Director</h1>
  <p align="center">
    <strong>Multimodal AI Storytelling — Text + Images + Audio + Video from a Single Prompt</strong>
  </p>
  <p align="center">
    <a href="#features">Features</a> •
    <a href="#architecture">Architecture</a> •
    <a href="#tech-stack">Tech Stack</a> •
    <a href="#quick-start">Quick Start</a> •
    <a href="#project-structure">Structure</a> •
    <a href="#testing">Testing</a> •
    <a href="#deployment">Deployment</a>
  </p>
</p>

---

## Overview

**Agentic Creative Director** is an AI-powered storytelling platform that transforms a single text prompt into a fully produced multimedia story — complete with a scripted narrative, AI-generated illustrations (Imagen 3), narrated audio (Gemini TTS), video clips (Veo 3.1), and a final stitched video with crossfade transitions (FFmpeg).

The system uses an **agentic architecture** — a root orchestrator coordinates specialized AI agents that each handle one stage of the creative pipeline, with a human-in-the-loop (HITL) feedback system that lets you accept, reject, modify, pause, or terminate generation at every step.

---

## Features

### 🧠 Agentic Multi-Agent Pipeline
- **Intake Agent** — Analyzes your prompt, extracts context, and asks smart clarifying questions with pre-built options
- **Director Agent** — Generates structured cinematic scripts with per-scene prompts for visuals, narration, and video
- **Image Agent** — Creates scene illustrations via **Imagen 3** with theme/palette consistency
- **Audio Agent** — Generates narration via **Gemini TTS** with configurable voice and speaking rate
- **Video Agent** — Produces 8-second clips via **Veo 3.1** with last-frame continuation for visual continuity
- **Stitch Agent** — Concatenates clips with **FFmpeg** crossfade transitions and audio muxing
- **Feedback Agent** — Processes HITL feedback and drives self-learning prompt improvement

### 🎯 Human-in-the-Loop (HITL)
- **5 feedback actions**: Accept, Reject (with reason), Modify (per-scene targeting), Pause, Terminate
- **Self-learning**: Rejection reasons and modification patterns are extracted and fed back to improve future prompts
- **Session persistence**: Pause anytime and resume later with your session ID (stored in GCS)

### 🔄 Model Provider Abstraction
- **Gemini** (primary) — Text, Image, Video, TTS, Vision
- **OpenAI** (fallback) — Text (GPT-4o), Image (DALL-E 3), TTS
- **Ollama** (local dev) — Text only, offline development
- Swap providers per capability via environment variables — no code changes

### 📡 Real-Time Streaming UI
- WebSocket-based streaming protocol with **12 event types**
- Interleaved display of text, images, audio, and video as they generate
- Progress bar, status badges, skeleton loading states
- Premium dark theme with glassmorphism, gradients, and micro-animations

### 🛡️ Resilience & Error Handling
- **Circuit breaker** pattern prevents cascading failures from flaky APIs
- **Auto-retry** with exponential backoff (configurable per capability)
- **User-choice degradation** — when retries fail, the user chooses: retry, skip, degrade (e.g., use image instead of video), or abort
- Per-capability error actions (video has different options than audio)

### 💰 Cost Management
- Pre-generation **cost estimate** with per-scene breakdown
- User confirmation before expensive operations (Veo video generation)
- Configurable via `ENABLE_COST_CONFIRMATION`

### 📊 Observability
- **Distributed tracing** with OpenTelemetry → Google Cloud Trace
- **Structured logging** with structlog (JSON format for Cloud Logging)
- Request tracing middleware (X-Trace-ID + response time headers)
- Per-request rate limiting

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (Next.js)                     │
│  page.tsx → useStoryStream → QuestionFlow / StoryStream  │
│              FeedbackPanel / CostConfirmation             │
└─────────────────┬───────────────────────────────────────┘
                  │ WebSocket (ws://host/ws/story)
┌─────────────────▼───────────────────────────────────────┐
│                   Backend (FastAPI)                       │
│  routes.py → middleware → OrchestratorAgent               │
│    ├── IntakeAgent     → Smart Questions                  │
│    ├── DirectorAgent   → Script Generation                │
│    ├── ImageAgent      → Imagen 3                         │
│    ├── AudioAgent      → Gemini TTS                       │
│    ├── VideoAgent      → Veo 3.1 (sequential, last-frame) │
│    ├── StitchAgent     → FFmpeg (xfade + mux)             │
│    └── FeedbackAgent   → HITL + Self-Learning             │
│                                                           │
│  ProviderRouter → GeminiProvider / OpenAIProvider / Local  │
│  StorageService → GCS (signed URLs) / Local fallback      │
│  SessionManager → In-memory + GCS persistence             │
└─────────────────────────────────────────────────────────┘
```

### Generation Pipeline

```
User Prompt
    │
    ▼
┌─────────┐    ┌──────────┐    ┌──────────────┐
│ Intake   │───▶│ Director │───▶│ Cost Estimate│
│ (Q & A)  │    │ (Script) │    │ (Confirm?)   │
└─────────┘    └──────────┘    └──────┬───────┘
                                      │ confirmed
                    ┌─────────────────▼──────────────┐
                    │  Per-Scene (parallel img+audio) │
                    │  ┌────────┐  ┌────────┐        │
                    │  │ Image  │  │ Audio  │        │
                    │  │(Imagen)│  │ (TTS)  │        │
                    │  └────────┘  └────────┘        │
                    └─────────────────┬──────────────┘
                                      │
                    ┌─────────────────▼──────────────┐
                    │  Sequential Video (Veo 3.1)    │
                    │  Scene 1 → last_frame → Scene 2│
                    │  → last_frame → Scene 3 → ...  │
                    └─────────────────┬──────────────┘
                                      │
                    ┌─────────────────▼──────────────┐
                    │  Stitch (FFmpeg crossfade)      │
                    │  + Audio Mux → Final Video      │
                    └─────────────────┬──────────────┘
                                      │
                    ┌─────────────────▼──────────────┐
                    │  HITL Feedback Loop             │
                    │  Accept / Reject / Modify /     │
                    │  Pause / Terminate              │
                    └────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.12, FastAPI, Uvicorn |
| **AI Models** | Gemini 2.5 Pro/Flash, Imagen 3, Veo 3.1, Gemini TTS |
| **Fallback Models** | OpenAI GPT-4o, DALL-E 3, TTS-1, Ollama (local) |
| **Agent Framework** | Google ADK (Agent Development Kit) |
| **Video Processing** | FFmpeg (crossfade, concat, audio mux) |
| **Frontend** | Next.js 15, React 19, TypeScript |
| **Streaming** | WebSocket (FastAPI native) |
| **Storage** | Google Cloud Storage (signed URLs) + local fallback |
| **Observability** | OpenTelemetry, Cloud Trace, structlog |
| **Schemas** | Pydantic v2 |
| **Containerization** | Docker, Docker Compose |
| **CI/CD** | Google Cloud Build |
| **Deployment** | Google Cloud Run |

---

## Quick Start

### Prerequisites

| Requirement | Version | Purpose |
|-------------|---------|---------|
| Python | 3.12+ | Backend runtime |
| Node.js | 20+ | Frontend runtime |
| FFmpeg | 6+ | Video stitching & audio mux |
| Docker | 24+ | *(Optional)* Containerized setup |
| Google AI API Key | — | **Required** — [Get one here](https://ai.google.dev/) |

---

### 🐧 Setup on Linux (Ubuntu 22.04 / 24.04)

<details>
<summary><strong>Click to expand Ubuntu setup</strong></summary>

#### 1. Install system dependencies

```bash
# Update packages
sudo apt update && sudo apt upgrade -y

# Python 3.12 (Ubuntu 24.04 ships with 3.12, for 22.04 use deadsnakes PPA)
sudo apt install -y python3.12 python3.12-venv python3-pip

# If on Ubuntu 22.04 and python3.12 is not available:
# sudo add-apt-repository ppa:deadsnakes/ppa -y
# sudo apt update
# sudo apt install -y python3.12 python3.12-venv

# Node.js 20 via NodeSource
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

# FFmpeg (needed for video stitching)
sudo apt install -y ffmpeg

# Verify installations
python3.12 --version   # → Python 3.12.x
node --version          # → v20.x.x
ffmpeg -version         # → ffmpeg version 6.x+
```

#### 2. (Optional) Install Docker

```bash
# Docker Engine
sudo apt install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Run Docker without sudo
sudo usermod -aG docker $USER
newgrp docker

# Verify
docker --version
docker compose version
```

</details>

---

### 🍎 Setup on macOS

<details>
<summary><strong>Click to expand macOS setup</strong></summary>

#### 1. Install Homebrew (if not installed)

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

#### 2. Install system dependencies

```bash
# Python 3.12
brew install python@3.12

# Node.js 20
brew install node@20
# Add to PATH if needed:
echo 'export PATH="/opt/homebrew/opt/node@20/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc

# FFmpeg (needed for video stitching)
brew install ffmpeg

# Verify installations
python3.12 --version   # → Python 3.12.x
node --version          # → v20.x.x
ffmpeg -version         # → ffmpeg version 7.x
```

#### 3. (Optional) Install Docker

```bash
# Docker Desktop for Mac
brew install --cask docker

# Launch Docker Desktop from Applications, then verify:
docker --version
docker compose version
```

</details>

---

### Common Setup (All Platforms)

#### 1. Clone & Configure

```bash
git clone <repo-url>
cd agent-director-cut

# Create your .env from the template
cp .env.example .env
```

Open `.env` in your editor and set at minimum:

```bash
GEMINI_API_KEY=your-google-ai-key-here
```

#### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python3.12 -m venv .venv

# Activate it
source .venv/bin/activate          # Linux / macOS

# Install dependencies
pip install -r requirements.txt

# Start the backend server
uvicorn app.main:app --reload --port 8000
```

✅ Verify: `curl http://localhost:8000/health` → `{"status": "healthy"}`

#### 3. Frontend Setup

```bash
# Open a new terminal
cd frontend

npm install
npm run dev
```

✅ Open `http://localhost:3000` — type a prompt and generate your story!

#### 4. Docker (Alternative — runs everything)

If you prefer Docker, skip steps 2 & 3 and just run:

```bash
# From project root
docker compose up --build
```

| Service | URL |
|---------|-----|
| Backend API | `http://localhost:8000` |
| Frontend UI | `http://localhost:3000` |
| Health Check | `http://localhost:8000/health` |

---

## Project Structure

```
agent-director-cut/
├── backend/
│   ├── app/
│   │   ├── agents/          # 8 ADK agents
│   │   │   ├── orchestrator.py     # Root pipeline agent
│   │   │   ├── intake_agent.py     # Smart question flow
│   │   │   ├── director_agent.py   # Script generation
│   │   │   ├── image_agent.py      # Imagen 3
│   │   │   ├── audio_agent.py      # Gemini TTS
│   │   │   ├── video_agent.py      # Veo 3.1 + last-frame
│   │   │   ├── stitch_agent.py     # Stitching orchestration
│   │   │   └── feedback_agent.py   # HITL + circuit breaker
│   │   ├── api/
│   │   │   ├── routes.py           # REST + WebSocket
│   │   │   └── middleware.py       # Tracing + rate limiting
│   │   ├── core/
│   │   │   ├── errors.py           # Error hierarchy
│   │   │   ├── session.py          # Session management
│   │   │   └── tracing.py          # OpenTelemetry + structlog
│   │   ├── models/
│   │   │   ├── provider.py         # Abstract interface
│   │   │   ├── gemini_provider.py  # Full Gemini/Vertex AI
│   │   │   ├── openai_provider.py  # OpenAI fallback
│   │   │   ├── local_provider.py   # Ollama local
│   │   │   └── router.py          # ProviderRouter + Factory
│   │   ├── schemas/
│   │   │   ├── story.py            # StoryScript, Scene, FullContext
│   │   │   ├── feedback.py         # FeedbackAction, CostEstimate
│   │   │   └── generation.py       # StreamEvent, WebSocket protocol
│   │   ├── services/
│   │   │   ├── storage.py          # GCS + local fallback
│   │   │   ├── asset_manager.py    # Asset lifecycle
│   │   │   └── video_stitcher.py   # FFmpeg operations
│   │   ├── config.py               # Centralized configuration
│   │   └── main.py                 # FastAPI entrypoint
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx            # Main page
│   │   │   ├── layout.tsx          # Root layout
│   │   │   └── globals.css         # Premium dark theme
│   │   ├── components/
│   │   │   ├── QuestionFlow.tsx    # Interactive question cards
│   │   │   ├── StoryStream.tsx     # Interleaved scene renderer
│   │   │   ├── FeedbackPanel.tsx   # HITL feedback (5 actions)
│   │   │   ├── CostConfirmation.tsx
│   │   │   └── ErrorOverlay.tsx    # User-choice error actions
│   │   └── hooks/
│   │       └── useStoryStream.ts   # WebSocket hook
│   ├── Dockerfile
│   └── package.json
├── tests/
│   ├── conftest.py
│   ├── unit/                       # 36 unit tests
│   └── integration/                # 8 integration tests
├── deploy/
│   └── cloudbuild.yaml             # CI/CD pipeline
├── .env.example                    # Full env var reference
└── docker-compose.yml              # Local development
```

---

## Configuration

All configuration is via environment variables. See [`.env.example`](.env.example) for the full reference.

### Key Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | — | **Required.** Google AI API key |
| `MODEL_DIRECTOR` | `gemini-2.5-pro` | Model for script generation |
| `MODEL_IMAGE` | `imagen-3.0-generate-002` | Image generation model |
| `MODEL_VIDEO` | `veo-3.1-generate` | Video generation model |
| `MODEL_TTS` | `gemini-2.5-flash-preview-tts` | Text-to-speech model |
| `PRIMARY_PROVIDER` | `gemini` | Primary AI provider |
| `OPENAI_API_KEY` | — | Optional OpenAI fallback key |
| `ENABLE_LOCAL_LLM` | `false` | Enable Ollama for offline dev |
| `ENABLE_COST_CONFIRMATION` | `true` | Prompt before Veo generation |
| `ENABLE_FEEDBACK_LOOP` | `true` | Enable HITL feedback |
| `VEO_CLIP_DURATION` | `8` | Seconds per video clip |
| `VIDEO_TRANSITION_TYPE` | `fade` | FFmpeg transition type |
| `GCS_BUCKET` | — | GCS bucket for asset storage |

---

## WebSocket Protocol

### Client → Server

| Type | Payload | When |
|------|---------|------|
| `start` | `{prompt: "..."}` | Begin generation |
| `answers` | `{data: {theme: "...", ...}}` | Answer intake questions |
| `feedback` | `{action: "accept\|reject\|modify\|pause\|terminate"}` | HITL response |
| `cost_response` | `{confirmed: bool}` | Approve/deny cost |
| `error_response` | `{action: "retry\|skip\|degrade\|abort"}` | Handle error |
| `resume` | `{session_id: "..."}` | Resume paused session |

### Server → Client

| Type | Description |
|------|-------------|
| `session` | Session ID on connect |
| `status` | Phase + progress updates |
| `question` | Intake questions with options |
| `script` | Generated story script |
| `text` | Per-scene narration text |
| `image` | Generated scene illustration |
| `audio` | Generated narration audio |
| `video_clip` | Generated video clip |
| `final_video` | Final stitched video |
| `cost_confirmation` | Cost estimate for approval |
| `feedback_request` | Request HITL feedback |
| `error` / `error_action` | Errors with user-choice actions |

---

## Testing

```bash
# Run all tests (from project root)
cd agent-director-cut
source backend/.venv/bin/activate
PYTHONPATH=backend python -m pytest tests/ -v

# Run only unit tests
PYTHONPATH=backend python -m pytest tests/unit/ -v

# Run only integration tests
PYTHONPATH=backend python -m pytest tests/integration/ -v
```

**Current status: 44/44 tests passing ✅**

| Suite | Tests | Coverage |
|-------|-------|----------|
| Intake Agent | 6 | Prompt analysis, question generation, answer merging |
| Director Agent | 5 | Script generation, scene numbering, targeted revision |
| Provider Factory | 6 | Provider creation, capability checks |
| Feedback System | 11 | Feedback processing, circuit breaker, error actions |
| Session Management | 8 | CRUD, persistence, active count |
| API Integration | 7 | Health check, sessions, WebSocket protocol |
| **Total** | **44** | |

---

## Deployment

See [**DEPLOYMENT.md**](DEPLOYMENT.md) for the complete deployment guide covering:
- Google Cloud Run setup
- Cloud Build CI/CD
- Secret Manager for API keys
- Cloud Storage bucket configuration
- Production environment variables

---

## Security

- **API Keys**: Managed via GCP Secret Manager (never committed)
- **Rate Limiting**: Per-IP with configurable thresholds
- **Input Validation**: Pydantic models + prompt length limits
- **Content Safety**: Model-level safety filters enabled
- **CORS**: Configurable origin allowlist
- **WebSocket Auth**: Token-based handshake
- **Storage**: Signed URLs with 24-hour expiry
- **Container**: Non-root user in Docker images

---

## License

MIT

---

<p align="center">
  Built with ❤️ using Google Gemini, Imagen 3, Veo 3.1, and the Google ADK
</p>
