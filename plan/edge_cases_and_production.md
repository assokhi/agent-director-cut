# Edge Cases, Production Hardening & Innovations — Creative Storyteller

---

## 1. Edge Cases & How to Handle Them

### 1.1 Content Generation

| Edge Case | Handling Strategy |
|---|---|
| **Veo returns safety-filtered video** | Detect empty/blocked response → rephrase prompt (remove violent/explicit terms) → retry. If still blocked, substitute with Imagen slideshow |
| **Imagen safety filter triggers** | Log blocked prompt → use fallback neutral prompt → inform user via stream event |
| **Generated clip doesn't match story** | Include story_summary_so_far + previous scene context in every prompt to maintain coherence |
| **Video resolution/codec mismatch** | Normalize all clips to same resolution/fps before stitching with FFmpeg preset |
| **Last frame extraction fails** | Fallback: use a text-to-video prompt with detailed visual description of where previous clip ended |
| **TTS accent mismatch** | Lock voice config for entire story; don't let LLM override voice selection mid-story |
| **Story goes off-rails after 3+ iterations** | Track prompt drift score; if modifications deviate too far, suggest "start fresh" option |
| **User provides contradictory modifications** | Feedback agent validates modifications against story context, asks for clarification |
| **Empty/gibberish user prompt** | Intake agent detects low-quality input → returns helpful error with prompt suggestions |
| **Very long prompt (>10K chars)** | Truncate with summary; inform user; extract key parameters |

### 1.2 Infrastructure

| Edge Case | Handling Strategy |
|---|---|
| **WebSocket disconnection mid-generation** | Auto-save state every scene; client auto-reconnects and resumes from last checkpoint |
| **Cloud Run cold start** | Keep min-instances=1 for backend; optimize container startup time |
| **GCS upload failure** | Retry 3x with backoff; fallback to returning base64 inline for small assets |
| **Veo API timeout (>5 min per clip)** | Set 8-min timeout per clip; if exceeded, retry with simpler prompt; max 2 retries |
| **Concurrent session limit** | Queue excess sessions; inform user of wait time; limit 3 concurrent per user |
| **Memory pressure from video processing** | Stream video bytes to disk instead of holding in memory; use temp files |
| **FFmpeg crashes on malformed input** | Validate each clip before stitching; skip corrupted clips with user notification |

---

## 2. Resilience Patterns

### 2.1 Circuit Breaker for External APIs

```python
class CircuitBreaker:
    """Prevents cascading failures from flaky external APIs."""
    
    def __init__(self, failure_threshold=5, reset_timeout=60):
        self.failures = 0
        self.threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state = "CLOSED"  # CLOSED → OPEN → HALF_OPEN
        self.last_failure = None
    
    async def call(self, func, *args, **kwargs):
        if self.state == "OPEN":
            if time.time() - self.last_failure > self.reset_timeout:
                self.state = "HALF_OPEN"
            else:
                raise CircuitOpenError("API temporarily unavailable")
        
        try:
            result = await func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failures = 0
            return result
        except Exception as e:
            self.failures += 1
            self.last_failure = time.time()
            if self.failures >= self.threshold:
                self.state = "OPEN"
            raise
```

### 2.2 User-Choice Failure Handling

When auto-retries exhaust, the system **pauses and asks the user** what to do — presenting contextual action buttons via the WebSocket `error_action` event:

```
┌─────────────────────────────────────────────────────────────────┐
│  ⚠️  Video generation for Scene 3 failed after 2 retries.       │
│                                                                 │
│  [🔄 Retry]  [🔄 Retry (simpler)]  [🖼️ Use Image]  [⏭️ Skip]  [⛔ Stop]  │
│                                                                 │
│  💡 "Use Image" will create a slideshow from the scene's        │
│     illustration with narration instead of a video clip.        │
└─────────────────────────────────────────────────────────────────┘
```

**Per-capability actions** — only relevant options are shown:

| Failure Type | Available Actions |
|---|---|
| **Video gen fails** | Retry, Retry (simpler prompt), Use Image slideshow, Skip scene, Stop |
| **Image gen fails** | Retry, Retry (simpler prompt), Use placeholder, Skip scene, Stop |
| **TTS fails** | Retry, Use backup voice, Skip audio (silent), Stop |
| **Script gen fails** | Retry, Retry (shorter story), Stop |
| **Stitch fails** | Retry, Use simple concat (no transitions), Download clips separately, Stop |
| **GCS upload fails** | Retry, Continue (return inline base64), Stop |

### 2.3 Error Flow: Auto-Retry → User Choice → Action

```python
class ErrorActionHandler:
    """Handles failures with auto-retry, then user-choice degradation."""

    async def handle_failure(self, error: Exception, context: ErrorContext, 
                             ws: WebSocket) -> ActionResult:
        # Step 1: Auto-retry silently (user sees spinner)
        retry_config = RETRY_CONFIG.get(context.capability)
        for attempt in range(retry_config["max_retries"]):
            try:
                return await context.retry_func()
            except Exception:
                delay = min(retry_config["base_delay"] * (2 ** attempt), 
                           retry_config["max_delay"])
                await asyncio.sleep(delay)
                await ws.send_json({
                    "type": "status",
                    "data": {"phase": f"retrying_{context.capability}", 
                             "attempt": attempt + 1,
                             "max_attempts": retry_config["max_retries"]}
                })

        # Step 2: Retries exhausted → ask user what to do
        actions = self._get_actions_for_capability(context.capability)
        await ws.send_json({
            "type": "error_action",
            "data": {
                "code": context.error_code,
                "message": f"{context.capability} failed for Scene {context.scene}: {error}",
                "scene": context.scene,
                "failed_capability": context.capability,
                "actions": actions
            }
        })

        # Step 3: Wait for user's choice
        response = await ws.receive_json()
        return await self._execute_user_choice(response["action"], context)

    async def _execute_user_choice(self, action: str, ctx: ErrorContext) -> ActionResult:
        match action:
            case "retry":
                return await ctx.retry_func()
            case "retry_simpler":
                ctx.simplify_prompt()  # Shorten/simplify the generation prompt
                return await ctx.retry_func()
            case "skip":
                return ActionResult(skipped=True, scene=ctx.scene)
            case "degrade":
                return await self._degrade(ctx)  # E.g., image slideshow instead of video
            case "abort":
                return ActionResult(abort=True)

    async def _degrade(self, ctx: ErrorContext) -> ActionResult:
        """Fallback to lower-quality alternative."""
        if ctx.capability == "video":
            # Use scene illustration as a 8-sec still with Ken Burns effect
            return await self._create_image_slideshow(ctx.scene_image, ctx.audio)
        elif ctx.capability == "image":
            return ActionResult(image=generate_placeholder(ctx.scene))
        elif ctx.capability == "tts":
            return ActionResult(audio=None, silent=True)  # Silent scene
```

### 2.4 Retry Configuration

```python
RETRY_CONFIG = {
    "gemini_text":    {"max_retries": 3, "base_delay": 1, "max_delay": 30},
    "imagen":         {"max_retries": 3, "base_delay": 2, "max_delay": 60},
    "veo":            {"max_retries": 2, "base_delay": 5, "max_delay": 120},
    "tts":            {"max_retries": 3, "base_delay": 1, "max_delay": 30},
    "gcs_upload":     {"max_retries": 3, "base_delay": 1, "max_delay": 15},
    "ffmpeg":         {"max_retries": 2, "base_delay": 2, "max_delay": 30},
}
```

---

## 3. Observability Deep Dive

### 3.1 Tracing Setup

```python
# backend/app/core/tracing.py
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

def setup_tracing(service_name: str):
    provider = TracerProvider(resource=Resource.create({
        "service.name": service_name,
        "service.version": os.getenv("APP_VERSION", "dev"),
    }))
    
    # Export to Cloud Trace
    exporter = CloudTraceSpanExporter(project_id=GCP_PROJECT_ID)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

tracer = trace.get_tracer("creative-director")

# Usage in agents
class VideoAgent:
    async def generate_clip(self, scene, last_frame):
        with tracer.start_as_current_span("video_agent.generate_clip") as span:
            span.set_attribute("scene.number", scene.number)
            span.set_attribute("model", "veo-3.1")
            span.set_attribute("has_last_frame", last_frame is not None)
            
            result = await self._call_veo(scene, last_frame)
            
            span.set_attribute("clip.duration", result.duration)
            span.set_attribute("clip.size_bytes", len(result.video_bytes))
            return result
```

### 3.2 Structured Logging

```python
# backend/app/core/logging.py
import structlog

def setup_logging():
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
    )

logger = structlog.get_logger()

# Usage
logger.info("video_clip_generated",
    session_id=session_id,
    scene_number=3,
    duration=8.0,
    generation_time_ms=45000,
    model="veo-3.1",
    cost_usd=3.20)
```

### 3.3 Key Metrics to Track

| Metric | Type | Purpose |
|---|---|---|
| `generation.duration` | Histogram | Time per generation by type (text/image/video/audio) |
| `generation.cost` | Counter | Running cost per session |
| `generation.errors` | Counter | Errors by type and API |
| `feedback.actions` | Counter | Accept/Reject/Modify distribution |
| `session.active` | Gauge | Current active sessions |
| `pipeline.throughput` | Histogram | End-to-end time (prompt → final video) |
| `websocket.connections` | Gauge | Active WebSocket connections |
| `retry.count` | Counter | Retries per API type |

---

## 4. Self-Learning Feedback Loop

### Design

```mermaid
flowchart TD
    FB[User Feedback] --> STORE[FeedbackStore<br/>Firestore]
    
    STORE --> ANALYZE[Pattern Analyzer]
    
    ANALYZE --> PP[Prompt Patterns<br/>What users like/dislike]
    ANALYZE --> VP[Visual Preferences<br/>Colors, styles, themes]
    ANALYZE --> AP[Audio Preferences<br/>Voice, tone, pace]
    
    PP --> ENHANCE[Prompt Enhancer]
    VP --> ENHANCE
    AP --> ENHANCE
    
    ENHANCE --> NEXT[Next Generation<br/>Improved Prompts]
    
    subgraph "Per-Session Learning"
        FB -->|Reject: "too dark"| S_ADJ[Session: Add "bright lighting" to prompts]
        FB -->|Modify: "blue hair"| S_ADJ
        S_ADJ --> NEXT
    end
    
    subgraph "Cross-Session Learning (Optional)"
        STORE -->|Aggregate| TRENDS[Common rejection patterns]
        TRENDS -->|Monthly| DEFAULTS[Update default prompt templates]
    end
```

### Implementation

```python
class FeedbackStore:
    async def record(self, session_id: str, feedback: FeedbackAction):
        # Store individual feedback
        await self.db.collection("feedback").add({
            "session_id": session_id,
            "action": feedback.action,
            "reason": feedback.reason,
            "target_scene": feedback.target_scene,
            "modifications": feedback.modifications,
            "timestamp": datetime.utcnow(),
        })

    async def get_session_preferences(self, session_id: str) -> dict:
        """Build preference profile from session history."""
        feedback_list = await self.db.collection("feedback")\
            .where("session_id", "==", session_id).get()
        
        preferences = {"avoid": [], "prefer": [], "modifications": []}
        for fb in feedback_list:
            if fb["action"] == "reject" and fb.get("reason"):
                preferences["avoid"].append(fb["reason"])
            if fb["action"] == "modify":
                preferences["modifications"].append(fb["modifications"])
        
        return preferences

    def build_enhancement_prompt(self, preferences: dict) -> str:
        """Generate prompt enhancement from learned preferences."""
        parts = []
        if preferences["avoid"]:
            parts.append(f"AVOID: {', '.join(preferences['avoid'])}")
        if preferences["modifications"]:
            # Extract patterns like "user prefers bright colors"
            patterns = self._extract_patterns(preferences["modifications"])
            parts.append(f"USER PREFERS: {', '.join(patterns)}")
        return "\n".join(parts)
```

---

## 5. Cost Management

### Estimated Costs Per Story

| Service | Cost | For |
|---|---|---|
| Gemini 2.5 Pro | ~$0.05 | Script + orchestration (~5K tokens) |
| Imagen 3 | ~$0.04/image × 6 scenes = $0.24 | Illustrations |
| Gemini TTS | ~$0.01/scene × 6 = $0.06 | Narration audio |
| Veo 3.1 | $0.40/sec × 8sec × 6 scenes = **$19.20** | Video clips |
| Cloud Storage | ~$0.01 | Asset storage |
| **Total** | **~$19.56** per 48-sec story | |

### Cost Controls

```python
# Pre-generation cost estimate
async def estimate_cost(script: StoryScript) -> CostEstimate:
    num_scenes = len(script.scenes)
    return CostEstimate(
        text=0.05,
        images=0.04 * num_scenes,
        audio=0.01 * num_scenes,
        video=0.40 * 8 * num_scenes,  # $0.40/sec × 8sec/scene
        total=0.05 + (0.04 + 0.01 + 3.20) * num_scenes,
    )

# User confirmation before expensive operations
async def confirm_generation(ws, estimate: CostEstimate):
    await ws.send_json({
        "type": "cost_confirmation",
        "data": {"estimated_cost": f"${estimate.total:.2f}",
                 "breakdown": estimate.to_dict()}
    })
    response = await ws.receive_json()
    return response.get("confirmed", False)
```

---

## 6. Environment Variables Reference

```bash
# === Core ===
APP_ENV=production              # development | staging | production
APP_VERSION=1.0.0
LOG_LEVEL=INFO

# === Primary Provider (fallback) ===
MODEL_PROVIDER=gemini           # gemini | openai | local

# === Per-Capability Model Selection ===
MODEL_DIRECTOR=gemini-2.5-pro        # LLM: orchestration & reasoning
MODEL_SCRIPT=gemini-2.5-pro          # LLM: script/story generation
MODEL_IMAGE=imagen-3.0-generate-002  # Image generation
MODEL_VIDEO=veo-3.1                  # Video generation
MODEL_TTS=gemini-2.5-flash-tts       # Text-to-speech
MODEL_VISION=gemini-2.5-flash        # Vision/analysis

# === API Keys ===
GEMINI_API_KEY=your-key         # Required if any Gemini/Imagen/Veo model used
OPENAI_API_KEY=                 # Required only if MODEL_* uses gpt-*/dall-e-*/openai-*
OLLAMA_BASE_URL=http://localhost:11434  # Required only if MODEL_* uses ollama/*

# === Google Cloud ===
GCP_PROJECT_ID=your-project
GCP_REGION=us-central1
GCS_BUCKET=creative-director-assets
GOOGLE_APPLICATION_CREDENTIALS=  # Path to service account JSON (local dev)

# === Feature Flags ===
ENABLE_LOCAL_LLM=false          # Remove before production deploy
ENABLE_FEEDBACK_LOOP=true
ENABLE_SELF_LEARNING=true
ENABLE_COST_CONFIRMATION=true
MAX_SCENES_PER_STORY=10
MAX_CONCURRENT_SESSIONS=10
MAX_FEEDBACK_ITERATIONS=5

# === Video Config ===
VEO_CLIP_DURATION=8
VIDEO_TRANSITION_TYPE=fade
VIDEO_TRANSITION_DURATION=0.5
VIDEO_ASPECT_RATIO=16:9

# === Audio Config ===
DEFAULT_VOICE=Kore
DEFAULT_LANGUAGE=en-US
TTS_SPEAKING_RATE=1.0

# === Observability ===
OTEL_EXPORTER=cloud_trace
OTEL_SERVICE_NAME=creative-director
ENABLE_TRACING=true
```

---

## 7. Innovative Additions

### 7.1 Story Templates Library

Pre-built templates for common use cases:
- **Marketing**: Product launch → Hero shot → Feature highlights → CTA
- **Education**: Concept intro → Diagram → Example → Summary
- **Social Media**: Hook (3s) → Story (5s) → CTA (2s)
- **Storybook**: Chapter pages with illustrations + narration

### 7.2 Style Transfer Across Scenes

Use the first generated image as a **style reference** for all subsequent images, ensuring visual consistency:

```python
async def generate_with_style_ref(self, scene, style_ref_image):
    prompt = f"{scene.visual_description}. Match the artistic style of the reference."
    return await imagen.generate(prompt=prompt, reference_images=[style_ref_image])
```

### 7.3 Multi-Export Formats

```python
EXPORT_PRESETS = {
    "youtube": {"resolution": "1920x1080", "fps": 30, "codec": "h264"},
    "instagram_reel": {"resolution": "1080x1920", "fps": 30, "codec": "h264"},
    "tiktok": {"resolution": "1080x1920", "fps": 30, "codec": "h264", "max_duration": 60},
    "twitter": {"resolution": "1280x720", "fps": 30, "codec": "h264", "max_duration": 140},
}
```

### 7.4 Progressive Quality Preview

Generate a quick low-quality preview first, then optionally upgrade to full quality:

```
Fast Preview (5 seconds): Imagen sketches + TTS preview
    ↓ (User approves direction)
Full Quality (3-5 minutes): Veo clips + polished audio + stitching
```

---

## 8. Security Considerations

| Area | Implementation |
|---|---|
| **API Keys** | GCP Secret Manager (never in code/env files in prod) |
| **Auth** | Firebase Auth or API key per user |
| **Rate Limiting** | 5 generations/hour per user (configurable) |
| **Input Validation** | Pydantic models for all inputs; max prompt length 5000 chars |
| **Content Safety** | Gemini safety filters ON; log blocked content for review |
| **CORS** | Whitelist frontend domain only |
| **WebSocket Auth** | Token-based auth on connection handshake |
| **Storage Access** | Signed URLs with 24h expiry; no public bucket access |
| **Dependency Scanning** | `pip-audit` in CI pipeline |

---

## 9. Production Deployment Checklist

```
□ All unit tests passing (>80% coverage)
□ Integration tests passing
□ E2E tests passing on staging
□ ENABLE_LOCAL_LLM=false
□ All secrets in GCP Secret Manager
□ Cloud Run min-instances=1 (avoid cold starts)
□ Cloud Run memory=4Gi (FFmpeg needs RAM)
□ Budget alerts configured ($50/day limit)
□ CORS configured for production domain only
□ Error alerting configured (Cloud Monitoring)
□ Health checks responding
□ Demo video recorded
□ README updated with setup instructions
□ Submission form completed
```
