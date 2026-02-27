# Creative Storyteller — Ultimate Implementation Guide

> **Gemini Live Agent Challenge** · 12-Day Hackathon · Production-Ready Agentic Multimodal Storytelling

---

## 1. Project Vision

Build an **Agentic Creative Director** that generates rich, mixed-media stories (text + images + audio narration + video clips) in a single cohesive flow. Users describe a theme → the agent asks smart clarifying questions → generates a scripted storyboard → produces synchronized multimedia assets → stitches them into a final video — all with human-in-the-loop feedback at every step.

---

## 2. Mandatory Requirements Checklist

| Requirement | Solution |
|---|---|
| Gemini Model | Gemini 2.5 Pro (director brain) + Gemini 2.5 Flash TTS (narration) |
| Google GenAI SDK or ADK | **ADK** for multi-agent orchestration |
| ≥1 Google Cloud Service | Cloud Run (hosting), Cloud Storage (assets), Vertex AI (Imagen 3 + Veo 3.1) |
| Interleaved Output | Streaming text + inline images + audio + video in single response flow |

---

## 3. Architecture Overview

```mermaid
graph TB
    subgraph "Frontend (Next.js)"
        UI[Streaming UI] --> WS[WebSocket Client]
    end

    subgraph "Backend (FastAPI on Cloud Run)"
        WS --> API[API Gateway]
        API --> ORC[Orchestrator Agent - ADK]

        subgraph "ADK Multi-Agent System"
            ORC --> IQ[Intake Agent<br/>Smart Questions]
            ORC --> DIR[Director Agent<br/>Script Generation]
            ORC --> IMG[Image Agent<br/>Imagen 3]
            ORC --> AUD[Audio Agent<br/>Gemini TTS]
            ORC --> VID[Video Agent<br/>Veo 3.1]
            ORC --> STITCH[Stitch Agent<br/>FFmpeg]
            ORC --> FB[Feedback Agent<br/>HITL Loop]
        end

        API --> TRACE[OpenTelemetry]
    end

    subgraph "Google Cloud"
        GCS[Cloud Storage]
        CR[Cloud Run]
        VAI[Vertex AI<br/>Imagen + Veo]
        CT[Cloud Trace]
        CL[Cloud Logging]
    end

    IMG --> VAI
    VID --> VAI
    STITCH --> GCS
    TRACE --> CT
    TRACE --> CL
```

---

## 4. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Agent Framework** | Google ADK (Python) | Multi-agent orchestration |
| **LLM** | Gemini 2.5 Pro | Story scripting, directing, reasoning |
| **Image Gen** | Imagen 3 (Vertex AI) | Illustration generation |
| **Video Gen** | Veo 3.1 (Vertex AI) | 8-sec clip generation with audio |
| **Narration** | Gemini 2.5 Flash TTS | Multi-speaker voice synthesis |
| **Video Stitching** | FFmpeg (ffmpeg-python) | Crossfade transitions, concat |
| **Backend** | FastAPI + WebSockets | Streaming API, real-time comms |
| **Frontend** | Next.js + React | Streaming interleaved UI |
| **Storage** | Google Cloud Storage | Asset persistence |
| **Hosting** | Cloud Run | Containerized deployment |
| **Observability** | OpenTelemetry → Cloud Trace/Logging | Distributed tracing |
| **Testing** | pytest + Playwright | Unit → Integration → E2E |
| **CI/CD** | Cloud Build + Artifact Registry | Automated deployment |
| **Local LLM (dev)** | Ollama (optional) | Offline development fallback |

---

## 5. Project Structure

```
agentic-creative-director/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entrypoint
│   │   ├── config.py                  # Env vars, model config
│   │   ├── api/
│   │   │   ├── routes.py             # REST + WebSocket endpoints
│   │   │   └── middleware.py         # Auth, CORS, rate limiting
│   │   ├── agents/
│   │   │   ├── orchestrator.py       # Root ADK agent
│   │   │   ├── intake_agent.py       # Smart question asking
│   │   │   ├── director_agent.py     # Story scripting
│   │   │   ├── image_agent.py        # Imagen 3 generation
│   │   │   ├── audio_agent.py        # TTS narration
│   │   │   ├── video_agent.py        # Veo 3.1 generation
│   │   │   ├── stitch_agent.py       # FFmpeg stitching
│   │   │   └── feedback_agent.py     # HITL feedback loop
│   │   ├── models/
│   │   │   ├── provider.py           # Model interface (Gemini/OpenAI/local)
│   │   │   ├── gemini_provider.py    # Gemini implementation
│   │   │   ├── openai_provider.py    # OpenAI fallback
│   │   │   └── local_provider.py     # Ollama local fallback
│   │   ├── services/
│   │   │   ├── storage.py            # GCS upload/download  
│   │   │   ├── video_stitcher.py     # FFmpeg operations
│   │   │   └── asset_manager.py      # Asset lifecycle
│   │   ├── core/
│   │   │   ├── session.py            # Session state management
│   │   │   ├── tracing.py            # OpenTelemetry setup
│   │   │   └── errors.py             # Error hierarchy
│   │   └── schemas/
│   │       ├── story.py              # Story/script models
│   │       ├── feedback.py           # HITL models
│   │       └── generation.py         # Generation request/response
│   ├── tests/
│   │   ├── unit/                     # Unit tests
│   │   ├── integration/              # Integration tests
│   │   └── e2e/                      # End-to-end tests
│   ├── Dockerfile
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                      # Next.js app router
│   │   ├── components/
│   │   │   ├── StoryStream.tsx       # Interleaved content renderer
│   │   │   ├── FeedbackPanel.tsx     # HITL controls
│   │   │   ├── QuestionFlow.tsx      # Smart intake questions
│   │   │   └── VideoPlayer.tsx       # Seamless video playback
│   │   ├── hooks/
│   │   │   └── useStoryStream.ts     # WebSocket streaming hook
│   │   └── lib/
│   │       └── api.ts                # API client
│   ├── Dockerfile
│   └── package.json
├── deploy/
│   ├── cloudbuild.yaml               # CI/CD pipeline
│   ├── cloud-run-backend.yaml        # Backend service config
│   └── cloud-run-frontend.yaml       # Frontend service config
├── .env.example
├── docker-compose.yml                # Local development
└── README.md
```

See [architecture_details.md](./architecture_details.md) for detailed class diagrams, sequence diagrams, and agent design.

See [12_day_schedule.md](./12_day_schedule.md) for the day-by-day development schedule.

See [testing_strategy.md](./testing_strategy.md) for the complete testing plan.

See [edge_cases_and_production.md](./edge_cases_and_production.md) for edge cases, resilience patterns, and production hardening.

---

## 6. Model Provider Interface (Multi-Model Support)

### 6.1 Per-Capability Model Configuration

Each capability (text, image, video, TTS) is independently configurable via env vars. This lets you mix providers (e.g., Gemini for video, OpenAI for text) and swap models without code changes.

| Capability | Env Var | Default | Options |
|---|---|---|---|
| **Director/Orchestrator LLM** | `MODEL_DIRECTOR` | `gemini-2.5-pro` | `gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-3-pro`, `gpt-4o`, `gpt-4o-mini`, `ollama/llama3` |
| **Script/Intake LLM** | `MODEL_SCRIPT` | `gemini-2.5-pro` | Same as Director |
| **Image Generation** | `MODEL_IMAGE` | `imagen-3.0-generate-002` | `imagen-3.0-generate-002`, `imagen-3.0-fast`, `dall-e-3` |
| **Video Generation** | `MODEL_VIDEO` | `veo-3.1` | `veo-3.1`, `veo-3-fast` |
| **Text-to-Speech** | `MODEL_TTS` | `gemini-2.5-flash-tts` | `gemini-2.5-flash-tts`, `gemini-2.5-flash-lite-tts`, `openai-tts-1`, `openai-tts-1-hd` |
| **Vision/Analysis** | `MODEL_VISION` | `gemini-2.5-flash` | `gemini-2.5-flash`, `gemini-2.5-pro`, `gpt-4o` |

### 6.2 ModelConfig — Centralized Configuration

```python
# backend/app/config.py
from dataclasses import dataclass, field
import os

@dataclass
class ModelConfig:
    """Granular model selection per capability — all env-driven with smart defaults."""

    # --- Provider-level (determines API keys & client setup) ---
    primary_provider: str = field(
        default_factory=lambda: os.getenv("MODEL_PROVIDER", "gemini"))

    # --- Per-capability model selection ---
    director_model: str = field(
        default_factory=lambda: os.getenv("MODEL_DIRECTOR", "gemini-2.5-pro"))
    script_model: str = field(
        default_factory=lambda: os.getenv("MODEL_SCRIPT", "gemini-2.5-pro"))
    image_model: str = field(
        default_factory=lambda: os.getenv("MODEL_IMAGE", "imagen-3.0-generate-002"))
    video_model: str = field(
        default_factory=lambda: os.getenv("MODEL_VIDEO", "veo-3.1"))
    tts_model: str = field(
        default_factory=lambda: os.getenv("MODEL_TTS", "gemini-2.5-flash-tts"))
    vision_model: str = field(
        default_factory=lambda: os.getenv("MODEL_VISION", "gemini-2.5-flash"))

    # --- API Keys ---
    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    openai_api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))

    # --- GCP ---
    gcp_project_id: str = field(
        default_factory=lambda: os.getenv("GCP_PROJECT_ID", ""))
    gcp_region: str = field(
        default_factory=lambda: os.getenv("GCP_REGION", "us-central1"))
    gcs_bucket: str = field(
        default_factory=lambda: os.getenv("GCS_BUCKET", ""))

    # --- Feature Flags ---
    enable_local_llm: bool = field(
        default_factory=lambda: os.getenv("ENABLE_LOCAL_LLM", "false").lower() == "true")
    enable_feedback_loop: bool = field(
        default_factory=lambda: os.getenv("ENABLE_FEEDBACK_LOOP", "true").lower() == "true")

    def get_provider_for_model(self, model_name: str) -> str:
        """Auto-detect provider from model name prefix."""
        if model_name.startswith(("gemini-", "imagen-", "veo-")):
            return "gemini"
        elif model_name.startswith(("gpt-", "dall-e-", "openai-")):
            return "openai"
        elif model_name.startswith("ollama/"):
            return "local"
        return self.primary_provider  # Fallback

    def validate(self):
        """Validate that required API keys exist for configured models."""
        providers_needed = set()
        for model in [self.director_model, self.script_model, self.image_model,
                      self.video_model, self.tts_model, self.vision_model]:
            providers_needed.add(self.get_provider_for_model(model))

        if "gemini" in providers_needed and not self.gemini_api_key:
            raise ValueError("GEMINI_API_KEY required for Gemini models")
        if "openai" in providers_needed and not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY required for OpenAI models")

# Global singleton
config = ModelConfig()
config.validate()
```

### 6.3 ModelProvider Interface

```python
# backend/app/models/provider.py
from abc import ABC, abstractmethod
from enum import Enum

class ModelCapability(Enum):
    TEXT = "text"
    IMAGE_GEN = "image_generation"
    VIDEO_GEN = "video_generation"
    TTS = "text_to_speech"
    VISION = "vision"

class ModelProvider(ABC):
    """Abstract interface — each provider implements what it supports."""

    @abstractmethod
    async def generate_text(self, prompt: str, model: str, **kwargs) -> str: ...

    @abstractmethod
    async def generate_image(self, prompt: str, model: str, **kwargs) -> bytes: ...

    @abstractmethod
    async def generate_video(self, prompt: str, model: str, **kwargs) -> bytes: ...

    @abstractmethod
    async def generate_speech(self, text: str, model: str, **kwargs) -> bytes: ...

    @abstractmethod
    def supports(self, capability: ModelCapability) -> bool: ...
```

### 6.4 ProviderRouter — Multi-Provider Dispatch

```python
# backend/app/models/router.py
class ProviderRouter:
    """Routes each capability to the correct provider based on model config."""

    def __init__(self, config: ModelConfig):
        self.config = config
        self._providers = {}  # Cache initialized providers

    def _get_provider(self, model_name: str) -> ModelProvider:
        provider_name = self.config.get_provider_for_model(model_name)
        if provider_name not in self._providers:
            self._providers[provider_name] = ProviderFactory.create(provider_name, self.config)
        return self._providers[provider_name]

    async def generate_text(self, prompt: str, purpose: str = "director", **kw) -> str:
        model = self.config.director_model if purpose == "director" else self.config.script_model
        return await self._get_provider(model).generate_text(prompt, model=model, **kw)

    async def generate_image(self, prompt: str, **kw) -> bytes:
        model = self.config.image_model
        return await self._get_provider(model).generate_image(prompt, model=model, **kw)

    async def generate_video(self, prompt: str, **kw) -> bytes:
        model = self.config.video_model
        return await self._get_provider(model).generate_video(prompt, model=model, **kw)

    async def generate_speech(self, text: str, **kw) -> bytes:
        model = self.config.tts_model
        return await self._get_provider(model).generate_speech(text, model=model, **kw)
```

### 6.5 `.env.example` — Complete Reference

```bash
# ============================================================
# Creative Director — Environment Configuration
# Copy to .env and fill in your values
# ============================================================

# --- Primary Provider (fallback if model prefix doesn't match) ---
MODEL_PROVIDER=gemini                 # gemini | openai | local

# --- Per-Capability Model Selection ---
# Each defaults to the best Gemini option. Override any individually.
MODEL_DIRECTOR=gemini-2.5-pro        # LLM for orchestration & reasoning
MODEL_SCRIPT=gemini-2.5-pro          # LLM for script/story generation
MODEL_IMAGE=imagen-3.0-generate-002  # Image generation model
MODEL_VIDEO=veo-3.1                  # Video generation model
MODEL_TTS=gemini-2.5-flash-tts       # Text-to-speech model
MODEL_VISION=gemini-2.5-flash        # Vision/analysis model

# --- API Keys ---
GEMINI_API_KEY=                       # Required if any Gemini model used
OPENAI_API_KEY=                       # Required only if OpenAI models used
OLLAMA_BASE_URL=http://localhost:11434  # Required only if local models used

# --- Google Cloud ---
GCP_PROJECT_ID=your-project-id
GCP_REGION=us-central1
GCS_BUCKET=creative-director-assets
GOOGLE_APPLICATION_CREDENTIALS=       # Path to service account JSON (local dev only)

# --- Feature Flags ---
ENABLE_LOCAL_LLM=false                # Set true for offline dev with Ollama
ENABLE_FEEDBACK_LOOP=true             # HITL feedback system
ENABLE_SELF_LEARNING=true             # Learn from user feedback
ENABLE_COST_CONFIRMATION=true         # Confirm before expensive Veo calls
MAX_SCENES_PER_STORY=10
MAX_CONCURRENT_SESSIONS=10
MAX_FEEDBACK_ITERATIONS=5

# --- Video Config ---
VEO_CLIP_DURATION=8                   # Seconds per video clip
VIDEO_TRANSITION_TYPE=fade            # fade | wipeleft | slideright | dissolve
VIDEO_TRANSITION_DURATION=0.5         # Transition duration in seconds
VIDEO_ASPECT_RATIO=16:9               # 16:9 | 9:16 | 1:1

# --- Audio Config ---
DEFAULT_VOICE=Kore                    # TTS voice name
DEFAULT_LANGUAGE=en-US                # Language code
TTS_SPEAKING_RATE=1.0                 # 0.5 (slow) to 2.0 (fast)

# --- App Config ---
APP_ENV=development                   # development | staging | production
APP_VERSION=1.0.0
LOG_LEVEL=INFO                        # DEBUG | INFO | WARNING | ERROR

# --- Observability ---
OTEL_EXPORTER=cloud_trace             # cloud_trace | console | none
OTEL_SERVICE_NAME=creative-director
ENABLE_TRACING=true
```

---

## 7. Core Agent Design (ADK)

### 7.1 Orchestrator (Root Agent)

```python
from google.adk.agents import LlmAgent, SequentialAgent, ParallelAgent, LoopAgent

# Sub-agents
intake = LlmAgent(name="intake", model="gemini-2.5-pro", tools=[ask_question_tool])
director = LlmAgent(name="director", model="gemini-2.5-pro", tools=[create_script_tool])
image_gen = LlmAgent(name="image_gen", tools=[generate_image_tool])
audio_gen = LlmAgent(name="audio_gen", tools=[generate_speech_tool])
video_gen = LlmAgent(name="video_gen", tools=[generate_video_clip_tool])
stitcher = LlmAgent(name="stitcher", tools=[stitch_video_tool])
feedback = LlmAgent(name="feedback", tools=[collect_feedback_tool])

# Pipeline
content_pipeline = SequentialAgent(
    name="content_pipeline",
    sub_agents=[intake, director,
        ParallelAgent(name="asset_gen", sub_agents=[image_gen, audio_gen]),
        video_gen, stitcher
    ]
)

# Main loop with HITL
root_agent = LoopAgent(
    name="creative_director",
    sub_agents=[content_pipeline, feedback],
    max_iterations=10  # Max refinement cycles
)
```

### 7.2 Sequential Video Generation (Last-Frame Continuation)

```python
async def generate_video_clip_tool(
    clip_prompt: str,
    scene_number: int,
    story_context: str,
    previous_clip_last_frame: Optional[bytes] = None,
    background_context: dict = None
) -> dict:
    """Generate 8-sec video clip with Veo 3.1, using last frame for continuity."""
    
    # Build enhanced prompt with background context
    enhanced_prompt = f"""
    Scene {scene_number}: {clip_prompt}
    Story context so far: {story_context}
    Visual continuity: Continue from the previous scene seamlessly.
    Theme: {background_context.get('theme', '')}
    Color palette: {background_context.get('colors', '')}
    Tone: {background_context.get('tone', '')}
    """
    
    if previous_clip_last_frame:
        # Use Veo's image-to-video for seamless continuation
        response = await veo_client.generate_video(
            prompt=enhanced_prompt,
            image=previous_clip_last_frame,  # Last frame of previous clip
            duration_seconds=8,
            aspect_ratio="16:9"
        )
    else:
        response = await veo_client.generate_video(
            prompt=enhanced_prompt,
            duration_seconds=8,
            aspect_ratio="16:9"
        )
    
    # Extract last frame for next clip's continuity
    last_frame = extract_last_frame(response.video_bytes)
    
    return {
        "video_bytes": response.video_bytes,
        "last_frame": last_frame,
        "scene_number": scene_number
    }
```

### 7.3 Smart Intake Agent (Question Flow)

```python
INTAKE_SYSTEM_PROMPT = """You are a creative intake specialist. Analyze the user's 
prompt and ask ONLY the essential missing questions needed for high-quality generation.

Rules:
1. First extract ALL information already provided in the prompt
2. Only ask for CRITICAL missing parameters (max 5 questions)
3. For each question, provide 3-4 options + "Custom" + "Auto-choose"
4. Categories to check: theme, visual style, color palette, voice tone, 
   story arc, transitions, target duration, aspect ratio
5. NEVER re-ask what's already been provided
6. If prompt is detailed enough, skip questions and proceed

Output format: JSON array of questions with options."""
```

---

## 8. Human-in-the-Loop (HITL) Feedback System

### Feedback Actions

| Action | Behavior |
|---|---|
| **Accept** | Finalize current segment, proceed to next |
| **Reject** | Discard + regenerate with optional reason (feeds learning) |
| **Modify/Tweak** | Apply specific change (color, tone, character, etc.) without full regen |
| **Terminate** | Stop generation loop, finalize what's complete |
| **Pause/Resume** | Persist state, user returns later to continue |

### Self-Learning Feedback Loop

```python
class FeedbackStore:
    """Stores rejection reasons and modification patterns to improve prompts."""
    
    async def record_feedback(self, session_id: str, feedback: Feedback):
        # Store in session state for this generation
        # Aggregate patterns across sessions (stored in Firestore/GCS)
        pass
    
    async def get_improvement_context(self, session_id: str) -> str:
        """Returns prompt enhancement based on past feedback."""
        recent = await self.get_recent_feedback(session_id)
        patterns = self._extract_patterns(recent)
        return f"Based on user preferences: {patterns}"
```

---

## 9. Verification Plan

### Automated Tests

```bash
# Unit tests (mock all external APIs)
cd backend && python -m pytest tests/unit/ -v --cov=app --cov-report=html

# Integration tests (uses real Gemini API with test project)  
cd backend && python -m pytest tests/integration/ -v --timeout=120

# E2E tests (Playwright browser tests)
cd frontend && npx playwright test

# Full test suite
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

### Manual Verification
1. **Streaming UI**: Open browser → enter story prompt → verify text/images/video appear progressively
2. **HITL Flow**: Generate a clip → click "Modify" → change a parameter → verify regeneration
3. **Video Continuity**: Generate 3+ clips → verify smooth transitions in final video
4. **Pause/Resume**: Pause mid-generation → close browser → reopen → resume same session

---

## 10. Key Implementation Decisions

> [!IMPORTANT]
> **Local vs Cloud LLM separation**: The `ModelProvider` abstraction with `ENABLE_LOCAL_LLM` flag allows clean removal of local Ollama logic before deployment. Set `MODEL_PROVIDER=gemini` in production.

> [!WARNING]
> **Veo 3.1 costs $0.40/sec** — implement generation budgets and user confirmation before video generation. A 1-minute video (8 clips) ≈ $25.60.

> [!CAUTION]
> **Video clip synchronization** is the hardest technical challenge. Extracting the last frame and using Veo's image-to-video API is the key technique. If Veo doesn't support this directly, fall back to generating scene-by-scene with very detailed continuity prompts.

---

## Next Steps

Review the companion documents for full details:
1. [Architecture Details](./architecture_details.md) — UML diagrams, class design, sequence flows
2. [12-Day Schedule](./12_day_schedule.md) — Day-by-day plan with milestones
3. [Testing Strategy](./testing_strategy.md) — Unit → Integration → E2E plan
4. [Edge Cases & Production](./edge_cases_and_production.md) — Resilience, edge cases, innovations
