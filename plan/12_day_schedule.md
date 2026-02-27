# 12-Day Development Schedule — Creative Storyteller

> Each day = ~8-10 hours of focused work. Milestones marked with ✅.

---

## Day 1: Foundation Setup

**Goal**: Project skeleton, dev environment, CI pipeline

| Task | Details |
|---|---|
| Init project structure | Backend (FastAPI) + Frontend (Next.js) as per plan |
| Python env | `pyproject.toml`, venv, install `google-adk`, `google-genai`, `ffmpeg-python` |
| Docker setup | `Dockerfile` (backend), `docker-compose.yml` for local dev |
| Config system | `config.py` with all env vars, `.env.example` |
| GCP setup | Create project, enable APIs (Vertex AI, Cloud Run, Cloud Storage, TTS) |
| API keys | Gemini API key, GCP service account, configure ADK |
| Git + CI | Init repo, `cloudbuild.yaml` stub, branch strategy |

**✅ Milestone**: `docker-compose up` runs empty FastAPI + Next.js apps

---

## Day 2: Model Provider & Core Services

**Goal**: Abstraction layer for multi-model support, basic service layer

| Task | Details |
|---|---|
| `ModelProvider` interface | Abstract class with `generate_text/image/video/speech` |
| `GeminiProvider` | Full implementation using GenAI SDK + Vertex AI |
| `OpenAIProvider` | Text + image + speech (no video) |
| `LocalProvider` | Ollama text-only wrapper |
| `ProviderFactory` | Env-driven provider selection |
| `StorageService` | GCS upload/download with signed URLs |
| `config.py` finalize | All env vars, feature flags (`ENABLE_LOCAL_LLM`) |
| Unit tests | Test provider factory, mock API responses |

**✅ Milestone**: Can call `provider.generate_text("Hello")` and get response from Gemini

---

## Day 3: ADK Agent Skeleton + Intake Agent

**Goal**: ADK project structure, working intake agent with smart questions

| Task | Details |
|---|---|
| ADK project init | `adk create creative_director`, configure root agent |
| IntakeAgent | System prompt for smart question extraction |
| Question logic | Parse user prompt → identify gaps → generate questions with options |
| `ask_question_tool` | ADK function tool for question generation |
| Session management | `SessionState` dataclass, in-memory store (Day 7: GCS) |
| WebSocket basic | FastAPI WebSocket endpoint, connect to ADK runner |
| Unit tests | Test intake agent with various prompt types |

**✅ Milestone**: Send prompt via WebSocket → get smart questions back → answer → get full context

---

## Day 4: Director Agent + Script Generation

**Goal**: AI-powered story scripting with structured output

| Task | Details |
|---|---|
| DirectorAgent | System prompt for cinematic script writing |
| Script schema | `StoryScript` / `Scene` Pydantic models |
| `create_script_tool` | Generates JSON script from full context |
| Background context | `BackgroundContext` model (theme, colors, tone, summary) |
| Per-scene prompts | Auto-generate Veo/Imagen prompts per scene |
| Script streaming | Stream scene text to frontend as generated |
| Revision support | `revise_script(script, feedback)` for HITL loop |
| Unit tests | Validate script structure, scene count, duration calc |

**✅ Milestone**: Prompt → smart questions → full context → structured JSON script with per-scene prompts

---

## Day 5: Image + Audio Generation Agents

**Goal**: Parallel image and audio generation working

| Task | Details |
|---|---|
| ImageAgent | Calls Imagen 3 via `generate_image_tool` |
| Image prompts | Enhanced from Director's visual_description per scene |
| Style consistency | Carry theme/palette across all scenes in prompt |
| AudioAgent | Calls Gemini 2.5 Flash TTS via `generate_speech_tool` |
| Voice config | Voice selection, tone control, multi-speaker support |
| ParallelAgent | Wire image + audio agents in parallel |
| Asset storage | Upload generated assets to GCS, track URLs |
| Stream events | Send `image` and `audio` events via WebSocket |
| Unit + integration | Mock + real API tests for both agents |

**✅ Milestone**: Script → parallel image + audio generation → assets stored in GCS → streamed to client

---

## Day 6: Video Generation Agent + Last-Frame Continuation

**Goal**: Sequential video clip generation with Veo 3.1

| Task | Details |
|---|---|
| VideoAgent | Calls Veo 3.1 via `generate_video_clip_tool` |
| Enhanced prompts | Scene prompt + background context + story summary |
| Last-frame extraction | `extract_last_frame()` using FFmpeg |
| Image-to-video | Veo 3.1 with `image` param for continuation |
| Sequential loop | Process clips 1→N, passing last_frame forward |
| Progress streaming | Send `video_clip` events + progress percentage |
| Cost guard | Confirm with user before generating (Veo = $0.40/sec) |
| Integration test | Generate 2-3 clips, verify last-frame continuity |

**✅ Milestone**: Generate 3+ sequential video clips with visual continuity between them

---

## Day 7: Video Stitching + FFmpeg Pipeline

**Goal**: Concatenate clips with crossfade transitions + audio muxing

| Task | Details |
|---|---|
| StitchService | FFmpeg wrapper using `ffmpeg-python` |
| Crossfade config | `xfade` filter with configurable duration + type |
| Chain xfades | Multiple clips → single output via chained filters |
| Audio muxing | Merge narration track with video |
| Transition types | `fade`, `wipeleft`, `slideright`, `dissolve` |
| Final upload | Upload stitched video to GCS |
| StitchAgent | ADK agent wrapping the service |
| Session persistence | Move SessionState to GCS/Firestore for pause/resume |
| Integration test | Stitch 3 clips with crossfade, verify output |

**✅ Milestone**: Full pipeline: prompt → questions → script → images + audio → video clips → stitched final video

---

## Day 8: Frontend — Streaming Interleaved UI

**Goal**: Beautiful Next.js UI with real-time interleaved content

| Task | Details |
|---|---|
| Next.js setup | App router, layouts, global styles |
| `useStoryStream` hook | WebSocket connection, event parsing, state management |
| `QuestionFlow` component | Interactive question cards with options |
| `StoryStream` component | Interleaved text + images + audio + video rendering |
| `VideoPlayer` component | Auto-play clips inline, final video player |
| Streaming UX | Typewriter text, fade-in images, loading skeletons |
| Responsive design | Mobile + desktop layouts |
| Dark mode | Premium dark theme with vibrant accents |

**✅ Milestone**: Visually stunning UI showing interleaved content streaming in real-time

---

## Day 9: Human-in-the-Loop Feedback System

**Goal**: Full HITL feedback cycle with all 5 actions

| Task | Details |
|---|---|
| `FeedbackPanel` component | Accept / Reject / Modify / Terminate / Pause buttons |
| Modification UI | Text input for specific changes, scene selector |
| FeedbackAgent | Process feedback, determine regen scope |
| Targeted regeneration | Modify only specific scene(s), preserve others |
| Pause/Resume | Serialize state → GCS, resume endpoint |
| FeedbackStore | Record all feedback for self-learning loop |
| Self-learning prompts | Append user preference patterns to future prompts |
| LoopAgent wiring | Full orchestrator loop with feedback gate |
| E2E test | Complete flow with feedback modify + accept |

**✅ Milestone**: Generate → get feedback → modify specific scene → re-stitch → accept final

---

## Day 10: Observability + Testing

**Goal**: Full observability stack + comprehensive test suite

| Task | Details |
|---|---|
| OpenTelemetry setup | `tracing.py` with spans for each agent/tool |
| Cloud Trace export | Configure OTLP exporter to GCP |
| Custom attributes | Model name, token usage, generation time, scene number |
| Structured logging | JSON logs with trace IDs, Cloud Logging integration |
| Error tracking | Custom error hierarchy, error spans with details |
| Unit tests | All agents mocked, all services mocked |
| Integration tests | Real Gemini API calls (limited), FFmpeg operations |
| E2E tests | Playwright: full flow, feedback flow, resume flow |
| Load test | Basic WebSocket load test with k6 or locust |

**✅ Milestone**: Full traces visible in Cloud Trace, >80% test coverage, all E2E passing

---

## Day 11: Deployment + Production Hardening

**Goal**: Deploy to GCP Cloud Run, production configuration

| Task | Details |
|---|---|
| Dockerfiles | Optimize for Cloud Run (multi-stage, FFmpeg binary) |
| Cloud Build | CI/CD pipeline: test → build → deploy |
| Cloud Run config | Backend + Frontend services, env vars, secrets |
| Secret Manager | API keys via GCP Secret Manager |
| Rate limiting | Per-user generation limits |
| CORS + Security | Proper origins, headers, content security |
| Health checks | `/health` endpoint, readiness probes |
| Remove local LLM | Set `ENABLE_LOCAL_LLM=false`, verify clean deployment |
| Smoke test | Full flow on production URL |

**✅ Milestone**: App live on Cloud Run URLs, full flow working in production

---

## Day 12: Polish + Demo Prep

**Goal**: Final polish, demo video, submission

| Task | Details |
|---|---|
| UI polish | Micro-animations, loading states, error messages |
| Demo scenario | Prepare 2-3 compelling demo prompts |
| Demo video | Record 3-minute walkthrough video |
| README | Project overview, setup guide, architecture diagram |
| Submission docs | Text description, repo link, demo URL, video link |
| Final testing | Full E2E on prod, test edge cases |
| Cost cleanup | Set budget alerts, verify billing |

**✅ Milestone**: Submission ready — working demo + video + docs

---

## Risk Buffers

| Risk | Mitigation | Buffer |
|---|---|---|
| Veo API latency/failures | Cache clips, retry with backoff, fallback to image slideshow | Day 6-7 |
| FFmpeg complexity | Pre-test filter chains, use simple concat as fallback | Day 7 |
| Frontend streaming bugs | Test with mock events first, isolate WebSocket logic | Day 8 |
| GCP quotas/billing | Request quota increases early, set budget alerts | Day 1 |
| ADK learning curve | Start with simple single-agent, add complexity gradually | Day 3 |

---

## Optional Features (if time remains after Day 12)

These are designed to plug into the existing architecture without refactoring:

1. **Gemini Live API integration** — Real-time voice interaction for feedback
2. **Template gallery** — Pre-built story templates (marketing, education, social)
3. **Collaborative editing** — Multiple users on same session
4. **Export formats** — MP4, GIF, Instagram Reels, TikTok dimensions
5. **Analytics dashboard** — Generation stats, feedback patterns, cost tracking
