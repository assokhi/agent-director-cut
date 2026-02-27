# Architecture Details — Creative Storyteller

## 1. System Architecture Diagram

```mermaid
graph TB
    subgraph "Client Layer"
        Browser[Browser - Next.js SSR]
        WS_C[WebSocket Client]
        Browser --> WS_C
    end

    subgraph "API Gateway (FastAPI)"
        WS_S[WebSocket Server]
        REST[REST Endpoints]
        MW[Middleware<br/>Auth · CORS · Rate Limit · Tracing]
        WS_C --> WS_S
        WS_S --> MW
        REST --> MW
    end

    subgraph "Agent Layer (Google ADK)"
        MW --> SM[Session Manager]
        SM --> ORC[Orchestrator<br/>LoopAgent]

        ORC --> IQ[Intake Agent]
        ORC --> SEQ[SequentialAgent: Pipeline]

        SEQ --> DIR[Director Agent<br/>Script Writer]
        SEQ --> PAR[ParallelAgent: Assets]
        SEQ --> VID_SEQ[SequentialAgent: Video Pipeline]

        PAR --> IMG_A[Image Agent]
        PAR --> AUD_A[Audio Agent]

        VID_SEQ --> VID_A[Video Agent<br/>Per-Clip Loop]
        VID_SEQ --> STI_A[Stitch Agent]

        ORC --> FB[Feedback Agent<br/>HITL]
    end

    subgraph "Service Layer"
        IMG_A --> IMG_S[ImageService]
        AUD_A --> AUD_S[AudioService]
        VID_A --> VID_S[VideoService]
        STI_A --> STI_S[StitchService]
        SM --> SESS[SessionStore]
        FB --> FBS[FeedbackStore]
    end

    subgraph "External APIs / GCP"
        IMG_S --> IMAGEN[Imagen 3<br/>Vertex AI]
        AUD_S --> TTS[Gemini 2.5 Flash TTS]
        VID_S --> VEO[Veo 3.1<br/>Vertex AI]
        STI_S --> FFMPEG[FFmpeg Binary]
        SESS --> GCS[Cloud Storage]
        FBS --> FS[Firestore]
    end

    subgraph "Observability"
        OTEL[OpenTelemetry Collector]
        MW --> OTEL
        OTEL --> CT[Cloud Trace]
        OTEL --> CL[Cloud Logging]
        OTEL --> CM[Cloud Monitoring]
    end
```

---

## 2. UML Sequence Diagrams

### 2.1 Complete Story Generation Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend
    participant API as FastAPI
    participant ORC as Orchestrator
    participant IQ as IntakeAgent
    participant DIR as DirectorAgent
    participant IMG as ImageAgent
    participant AUD as AudioAgent
    participant VID as VideoAgent
    participant STI as StitchAgent
    participant FB as FeedbackAgent

    User->>FE: "Tell me a cyberpunk detective story"
    FE->>API: WebSocket: {type: "start", prompt: "..."}
    API->>ORC: create_session() + run()

    Note over ORC: Loop Iteration 1

    ORC->>IQ: analyze_prompt(user_prompt)
    IQ->>IQ: Extract existing info from prompt
    IQ->>IQ: Identify missing critical params

    alt Missing Parameters
        IQ-->>API: stream {type:"question", data: questions[]}
        API-->>FE: WebSocket: questions
        FE-->>User: Show question UI with options
        User->>FE: Answer questions
        FE->>API: {type:"answers", data: {...}}
        API->>IQ: update_context(answers)
    end

    IQ->>ORC: context_complete ✓

    ORC->>DIR: generate_script(full_context)
    DIR->>DIR: Create structured script JSON
    DIR-->>API: stream {type:"script", scenes:[]}
    API-->>FE: Script preview (text narrative)
    FE-->>User: Show story text streaming

    Note over ORC: Parallel Asset Generation
    par Image Generation
        ORC->>IMG: generate_illustrations(scenes)
        loop For each scene
            IMG->>IMG: Call Imagen 3 API
            IMG-->>API: stream {type:"image", scene:N, url:"..."}
            API-->>FE: Inline image appears
        end
    and Audio Generation
        ORC->>AUD: generate_narration(script)
        loop For each scene
            AUD->>AUD: Call Gemini TTS API
            AUD-->>API: stream {type:"audio", scene:N, url:"..."}
            API-->>FE: Audio clip ready
        end
    end

    Note over ORC: Sequential Video Generation
    ORC->>VID: generate_clips(scenes, images)
    loop For each scene (1 to N)
        VID->>VID: Build enhanced prompt<br/>(scene + context + background)
        alt scene > 1
            VID->>VID: Use last_frame from previous clip
            VID->>VID: Call Veo 3.1 image-to-video
        else scene == 1
            VID->>VID: Call Veo 3.1 text-to-video
        end
        VID->>VID: Extract last frame
        VID-->>API: stream {type:"video_clip", scene:N}
        API-->>FE: Video clip preview
    end

    ORC->>STI: stitch_clips(all_clips, transitions)
    STI->>STI: FFmpeg xfade concatenation
    STI-->>API: {type:"final_video", url:"..."}
    API-->>FE: Final video player
    FE-->>User: Show final result

    Note over ORC: HITL Feedback
    ORC->>FB: collect_feedback()
    FB-->>API: stream {type:"feedback_request"}
    API-->>FE: Show feedback UI
    FE-->>User: Accept / Reject / Modify / Terminate / Pause

    alt Accept
        User->>FE: Click Accept
        FE->>API: {type:"feedback", action:"accept"}
        ORC->>ORC: Break loop, finalize
    else Modify
        User->>FE: "Change hair color to blue"
        FE->>API: {type:"feedback", action:"modify", details:"..."}
        FB->>FB: Record modification for learning
        Note over ORC: Loop Iteration 2 (targeted regen)
    else Reject
        User->>FE: "Too dark, make it brighter"
        FE->>API: {type:"feedback", action:"reject", reason:"..."}
        FB->>FB: Store rejection reason for learning
        Note over ORC: Loop Iteration 2 (full regen)
    else Pause
        User->>FE: Click Pause
        FE->>API: {type:"feedback", action:"pause"}
        API->>ORC: persist_state()
        Note over ORC: State saved to GCS/Firestore
    else Terminate
        User->>FE: Click Terminate
        FE->>API: {type:"feedback", action:"terminate"}
        ORC->>ORC: Finalize with current assets
    end
```

### 2.2 Video Stitching Pipeline

```mermaid
sequenceDiagram
    participant VID as VideoAgent
    participant STI as StitchService
    participant FF as FFmpeg
    participant GCS as CloudStorage

    VID->>STI: stitch_request(clips[], transition_config)

    STI->>STI: Validate all clips exist
    STI->>STI: Verify codec/resolution compatibility
    STI->>STI: Calculate xfade offsets

    loop For each adjacent pair (clip_i, clip_i+1)
        STI->>FF: Build xfade filter_complex
        Note right of FF: xfade=transition=fade:<br/>duration=0.5:offset=7.5
    end

    STI->>FF: Execute filter chain
    FF-->>STI: final_video.mp4

    STI->>STI: Mux audio narration track
    STI->>FF: ffmpeg -i video -i audio_concat -c:v copy
    FF-->>STI: final_with_audio.mp4

    STI->>GCS: Upload final video
    GCS-->>STI: signed_url
    STI-->>VID: {url: signed_url, duration: total}
```

---

## 3. Class Diagrams

### 3.1 Agent Hierarchy

```mermaid
classDiagram
    class BaseAgent {
        <<ADK>>
        +name: str
        +sub_agents: list
        +run(context) AsyncIterator
    }

    class LlmAgent {
        <<ADK>>
        +model: str
        +tools: list[Tool]
        +system_instruction: str
    }

    class SequentialAgent {
        <<ADK>>
        +sub_agents: list[BaseAgent]
    }

    class ParallelAgent {
        <<ADK>>
        +sub_agents: list[BaseAgent]
    }

    class LoopAgent {
        <<ADK>>
        +sub_agents: list[BaseAgent]
        +max_iterations: int
    }

    BaseAgent <|-- LlmAgent
    BaseAgent <|-- SequentialAgent
    BaseAgent <|-- ParallelAgent
    BaseAgent <|-- LoopAgent

    class OrchestratorAgent {
        -session_manager: SessionManager
        -feedback_store: FeedbackStore
        +run(user_prompt) AsyncIterator[StreamEvent]
    }

    class IntakeAgent {
        +analyze_prompt(prompt) QuestionSet
        +merge_answers(answers) FullContext
    }

    class DirectorAgent {
        +generate_script(context) StoryScript
        +revise_script(script, feedback) StoryScript
    }

    class ImageAgent {
        +generate_illustration(scene) ImageAsset
    }

    class AudioAgent {
        +generate_narration(scene, voice) AudioAsset
    }

    class VideoAgent {
        +generate_clip(scene, last_frame) VideoClip
        +extract_last_frame(clip) bytes
    }

    class StitchAgent {
        +stitch_clips(clips[], config) FinalVideo
    }

    class FeedbackAgent {
        +collect_feedback() FeedbackAction
        +apply_modification(feedback) ModificationPlan
    }

    LoopAgent <|-- OrchestratorAgent
    LlmAgent <|-- IntakeAgent
    LlmAgent <|-- DirectorAgent
    LlmAgent <|-- ImageAgent
    LlmAgent <|-- AudioAgent
    LlmAgent <|-- VideoAgent
    LlmAgent <|-- StitchAgent
    LlmAgent <|-- FeedbackAgent
```

### 3.2 Model Provider Hierarchy

```mermaid
classDiagram
    class ModelProvider {
        <<abstract>>
        +generate_text(prompt, **kw) str
        +generate_image(prompt, **kw) bytes
        +generate_video(prompt, **kw) bytes
        +generate_speech(text, **kw) bytes
        +supports(capability) bool
    }

    class GeminiProvider {
        -genai_client: GenerativeModel
        -imagen_client: ImageGenerationModel
        -veo_client: VideoGenerationModel
        -tts_model: str
        +generate_text() str
        +generate_image() bytes
        +generate_video() bytes
        +generate_speech() bytes
    }

    class OpenAIProvider {
        -client: OpenAI
        +generate_text() str
        +generate_image() bytes
        +generate_speech() bytes
        +generate_video() NOT SUPPORTED
    }

    class LocalProvider {
        -ollama_url: str
        +generate_text() str
        +generate_image() NOT SUPPORTED
        +generate_video() NOT SUPPORTED
        +generate_speech() NOT SUPPORTED
    }

    class ProviderFactory {
        +create(provider_name: str) ModelProvider
    }

    ModelProvider <|-- GeminiProvider
    ModelProvider <|-- OpenAIProvider
    ModelProvider <|-- LocalProvider
    ProviderFactory --> ModelProvider : creates
```

### 3.3 Core Domain Models

```mermaid
classDiagram
    class StoryScript {
        +title: str
        +theme: str
        +total_duration: int
        +scenes: list[Scene]
        +background_context: BackgroundContext
    }

    class Scene {
        +number: int
        +narration_text: str
        +visual_description: str
        +duration_seconds: int = 8
        +transition: TransitionType
        +voice_config: VoiceConfig
    }

    class BackgroundContext {
        +theme: str
        +color_palette: list[str]
        +tone: str
        +visual_style: str
        +story_summary_so_far: str
    }

    class VideoClip {
        +scene_number: int
        +video_bytes: bytes
        +last_frame: bytes
        +duration: float
        +gcs_url: str
    }

    class FeedbackAction {
        +action: ActionType
        +reason: Optional[str]
        +modifications: Optional[dict]
        +target_scene: Optional[int]
    }

    class ActionType {
        <<enum>>
        ACCEPT
        REJECT
        MODIFY
        TERMINATE
        PAUSE
    }

    class StreamEvent {
        +type: EventType
        +scene_number: Optional[int]
        +data: Any
        +timestamp: datetime
    }

    class EventType {
        <<enum>>
        QUESTION
        SCRIPT
        TEXT
        IMAGE
        AUDIO
        VIDEO_CLIP
        FINAL_VIDEO
        FEEDBACK_REQUEST
        STATUS
        ERROR
    }

    StoryScript *-- Scene : contains
    StoryScript *-- BackgroundContext
    Scene --> VideoClip : generates
    FeedbackAction --> ActionType
    StreamEvent --> EventType
```

---

## 4. WebSocket Streaming Protocol

### Event Types (Server → Client)

```json
// Question prompt
{"type": "question", "data": {"questions": [
  {"id": "theme", "text": "What visual style?", 
   "options": ["Cyberpunk", "Fantasy", "Noir", "Custom", "Auto"]}
]}}

// Story text streaming
{"type": "text", "scene": 1, "data": "The rain hammered against..."}

// Inline image
{"type": "image", "scene": 1, "data": {"url": "gs://...", "caption": "..."}}

// Audio narration ready
{"type": "audio", "scene": 1, "data": {"url": "gs://...", "duration": 8.2}}

// Video clip ready
{"type": "video_clip", "scene": 1, "data": {"url": "gs://...", "duration": 8.0}}

// Final stitched video
{"type": "final_video", "data": {"url": "gs://...", "duration": 48.0}}

// Request feedback
{"type": "feedback_request", "data": {"options": ["accept","reject","modify","terminate","pause"]}}

// Status updates
{"type": "status", "data": {"phase": "generating_video", "progress": 0.6}}

// Errors with user action choices
// After auto-retries exhaust, the frontend shows action buttons
{"type": "error_action", "data": {
  "code": "VEO_TIMEOUT",
  "message": "Video generation for Scene 3 timed out after 2 retries.",
  "scene": 3,
  "failed_capability": "video",
  "actions": [
    {"id": "retry", "label": "🔄 Retry", "description": "Try generating again"},
    {"id": "retry_simpler", "label": "🔄 Retry (simpler)", "description": "Retry with a shorter/simpler prompt"},
    {"id": "skip", "label": "⏭️ Skip Scene", "description": "Skip this scene and continue"},
    {"id": "degrade", "label": "🖼️ Use Image Instead", "description": "Use a still image slideshow for this scene"},
    {"id": "abort", "label": "⛔ Stop Generation", "description": "Finalize with what's completed so far"}
  ]
}}

// Simple non-blocking errors (auto-resolved, informational only)
{"type": "error", "data": {"code": "TTS_FALLBACK", "message": "Switched to backup voice", "auto_resolved": true}}
```

### Client → Server Messages

```json
// Start generation
{"type": "start", "prompt": "A cyberpunk detective story..."}

// Answer questions
{"type": "answers", "data": {"theme": "Cyberpunk", "tone": "Dark"}}

// Submit feedback
{"type": "feedback", "action": "modify", "details": "Change hair to blue", "target_scene": 2}

// Resume paused session
{"type": "resume", "session_id": "abc-123"}

// Respond to error action prompt
{"type": "error_response", "action": "degrade", "scene": 3}
// Possible actions: retry | retry_simpler | skip | degrade | abort
```

---

## 5. State Management

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Intake: User submits prompt
    Intake --> Questioning: Missing params detected
    Questioning --> Intake: Answers received
    Intake --> Scripting: Context complete
    Scripting --> Generating: Script approved
    
    state Generating {
        [*] --> Images
        [*] --> Audio
        Images --> VideoPipeline
        Audio --> VideoPipeline
        
        state VideoPipeline {
            [*] --> Clip1
            Clip1 --> Clip2: last_frame
            Clip2 --> ClipN: last_frame
            ClipN --> Stitching
        }
    }
    
    Generating --> FeedbackWait: Assets ready
    FeedbackWait --> Accepted: User accepts
    FeedbackWait --> Modifying: User modifies
    FeedbackWait --> Generating: User rejects (regen)
    FeedbackWait --> Paused: User pauses
    FeedbackWait --> Finalized: User terminates
    Modifying --> Generating: Targeted regen
    Paused --> FeedbackWait: User resumes
    Accepted --> Finalized
    Finalized --> [*]
```

### Session Persistence Schema

```python
@dataclass
class SessionState:
    session_id: str
    user_id: str
    status: SessionStatus  # ACTIVE | PAUSED | COMPLETED | FAILED
    prompt: str
    context: dict           # Full intake context
    script: Optional[StoryScript]
    generated_assets: dict  # {scene_N: {image: url, audio: url, video: url}}
    current_scene: int
    last_frame: Optional[bytes]
    feedback_history: list[FeedbackAction]
    created_at: datetime
    updated_at: datetime
    
    # Serialized to GCS JSON for pause/resume
```

---

## 6. Error Handling Strategy

```mermaid
flowchart TD
    ERR[Error Occurs] --> TYPE{Error Type?}
    
    TYPE -->|API Rate Limit| RL[Exponential Backoff<br/>max 3 retries]
    TYPE -->|Veo Timeout| VT[Retry with simpler prompt<br/>or shorter duration]
    TYPE -->|Imagen Safety Filter| SF[Log + Rephrase prompt<br/>Remove problematic terms]
    TYPE -->|Network Error| NE[Retry with backoff<br/>Switch endpoint if available]
    TYPE -->|Budget Exceeded| BE[Notify user<br/>Offer to continue with images only]
    TYPE -->|FFmpeg Failure| FF[Fallback: simple concat<br/>No transitions]
    TYPE -->|Session Expired| SE[Auto-save state<br/>Offer resume link]
    
    RL --> OK{Success?}
    VT --> OK
    SF --> OK
    NE --> OK
    OK -->|Yes| CONTINUE[Continue Pipeline]
    OK -->|No| GRACEFUL[Graceful Degradation<br/>Return partial result + error info]
```
