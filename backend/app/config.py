"""
Creative Director — Centralized Configuration

All settings are env-driven via ModelConfig dataclass.
Each AI capability (text, image, video, TTS) is independently configurable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ModelConfig:
    """Granular model selection per capability — all env-driven with smart defaults."""

    # --- Provider-level (determines API keys & client setup) ---
    primary_provider: str = field(
        default_factory=lambda: os.getenv("MODEL_PROVIDER", "gemini")
    )

    # --- Per-capability model selection ---
    director_model: str = field(
        default_factory=lambda: os.getenv("MODEL_DIRECTOR", "gemini-2.5-pro")
    )
    script_model: str = field(
        default_factory=lambda: os.getenv("MODEL_SCRIPT", "gemini-2.5-pro")
    )
    image_model: str = field(
        default_factory=lambda: os.getenv("MODEL_IMAGE", "imagen-3.0-generate-002")
    )
    video_model: str = field(
        default_factory=lambda: os.getenv("MODEL_VIDEO", "veo-3.1")
    )
    tts_model: str = field(
        default_factory=lambda: os.getenv("MODEL_TTS", "gemini-2.5-flash-tts")
    )
    vision_model: str = field(
        default_factory=lambda: os.getenv("MODEL_VISION", "gemini-2.5-flash")
    )

    # --- API Keys ---
    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "")
    )
    openai_api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "")
    )
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )

    # --- GCP ---
    gcp_project_id: str = field(
        default_factory=lambda: os.getenv("GCP_PROJECT_ID", "")
    )
    gcp_region: str = field(
        default_factory=lambda: os.getenv("GCP_REGION", "us-central1")
    )
    gcs_bucket: str = field(
        default_factory=lambda: os.getenv("GCS_BUCKET", "")
    )

    # --- Feature Flags ---
    enable_local_llm: bool = field(
        default_factory=lambda: os.getenv("ENABLE_LOCAL_LLM", "false").lower() == "true"
    )
    enable_feedback_loop: bool = field(
        default_factory=lambda: os.getenv("ENABLE_FEEDBACK_LOOP", "true").lower() == "true"
    )
    enable_self_learning: bool = field(
        default_factory=lambda: os.getenv("ENABLE_SELF_LEARNING", "true").lower() == "true"
    )
    enable_cost_confirmation: bool = field(
        default_factory=lambda: os.getenv("ENABLE_COST_CONFIRMATION", "true").lower() == "true"
    )

    # --- Limits ---
    max_scenes_per_story: int = field(
        default_factory=lambda: int(os.getenv("MAX_SCENES_PER_STORY", "10"))
    )
    max_concurrent_sessions: int = field(
        default_factory=lambda: int(os.getenv("MAX_CONCURRENT_SESSIONS", "10"))
    )
    max_feedback_iterations: int = field(
        default_factory=lambda: int(os.getenv("MAX_FEEDBACK_ITERATIONS", "5"))
    )

    # --- Video Config ---
    veo_clip_duration: int = field(
        default_factory=lambda: int(os.getenv("VEO_CLIP_DURATION", "8"))
    )
    video_transition_type: str = field(
        default_factory=lambda: os.getenv("VIDEO_TRANSITION_TYPE", "fade")
    )
    video_transition_duration: float = field(
        default_factory=lambda: float(os.getenv("VIDEO_TRANSITION_DURATION", "0.5"))
    )
    video_aspect_ratio: str = field(
        default_factory=lambda: os.getenv("VIDEO_ASPECT_RATIO", "16:9")
    )

    # --- Audio Config ---
    default_voice: str = field(
        default_factory=lambda: os.getenv("DEFAULT_VOICE", "Kore")
    )
    default_language: str = field(
        default_factory=lambda: os.getenv("DEFAULT_LANGUAGE", "en-US")
    )
    tts_speaking_rate: float = field(
        default_factory=lambda: float(os.getenv("TTS_SPEAKING_RATE", "1.0"))
    )

    # --- App Config ---
    app_env: str = field(
        default_factory=lambda: os.getenv("APP_ENV", "development")
    )
    app_version: str = field(
        default_factory=lambda: os.getenv("APP_VERSION", "1.0.0")
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )

    # --- Observability ---
    otel_exporter: str = field(
        default_factory=lambda: os.getenv("OTEL_EXPORTER", "console")
    )
    otel_service_name: str = field(
        default_factory=lambda: os.getenv("OTEL_SERVICE_NAME", "creative-director")
    )
    enable_tracing: bool = field(
        default_factory=lambda: os.getenv("ENABLE_TRACING", "true").lower() == "true"
    )

    def get_provider_for_model(self, model_name: str) -> str:
        """Auto-detect provider from model name prefix."""
        if model_name.startswith(("gemini-", "imagen-", "veo-")):
            return "gemini"
        elif model_name.startswith(("gpt-", "dall-e-", "openai-")):
            return "openai"
        elif model_name.startswith("ollama/"):
            return "local"
        return self.primary_provider  # Fallback

    def validate(self) -> None:
        """Validate that required API keys exist for configured models."""
        providers_needed: set[str] = set()
        for model in [
            self.director_model,
            self.script_model,
            self.image_model,
            self.video_model,
            self.tts_model,
            self.vision_model,
        ]:
            providers_needed.add(self.get_provider_for_model(model))

        if "gemini" in providers_needed and not self.gemini_api_key:
            import warnings
            warnings.warn(
                "GEMINI_API_KEY not set — Gemini models will fail at runtime. "
                "Set GEMINI_API_KEY in your .env file.",
                UserWarning,
                stacklevel=2,
            )
        if "openai" in providers_needed and not self.openai_api_key:
            import warnings
            warnings.warn(
                "OPENAI_API_KEY not set — OpenAI models will fail at runtime.",
                UserWarning,
                stacklevel=2,
            )

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


def get_config() -> ModelConfig:
    """Create and validate a ModelConfig instance."""
    from dotenv import load_dotenv
    load_dotenv()
    cfg = ModelConfig()
    cfg.validate()
    return cfg
