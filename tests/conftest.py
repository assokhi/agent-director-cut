"""
Test fixtures and configuration for pytest.
"""

import asyncio
import pytest
from typing import Generator

from app.config import ModelConfig


@pytest.fixture
def config() -> ModelConfig:
    """Create a test configuration (no real API keys)."""
    return ModelConfig(
        gemini_api_key="test-gemini-key",
        openai_api_key="",
        gcp_project_id="test-project",
        gcp_region="us-central1",
        gcs_bucket="",
        primary_provider="gemini",
        director_model="gemini-2.5-pro",
        script_model="gemini-2.5-flash",
        image_model="imagen-3.0-generate-002",
        video_model="veo-3.1-generate",
        tts_model="gemini-2.5-flash-preview-tts",
        vision_model="gemini-2.5-pro",
        enable_local_llm=False,
        enable_cost_confirmation=False,
        enable_feedback_loop=True,
        max_scenes_per_story=10,
        max_feedback_iterations=5,
        veo_clip_duration=8,
        video_transition_type="fade",
        video_transition_duration=0.5,
    )


@pytest.fixture
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
