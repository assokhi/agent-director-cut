"""
Abstract Model Provider interface.

Each AI provider (Gemini, OpenAI, Local/Ollama) implements this interface.
The ProviderRouter dispatches to the correct provider based on model config.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Optional


class ModelCapability(str, Enum):
    """Capabilities a model provider can support."""
    TEXT = "text"
    IMAGE_GEN = "image_generation"
    VIDEO_GEN = "video_generation"
    TTS = "text_to_speech"
    VISION = "vision"


class ModelProvider(ABC):
    """Abstract interface — each provider implements what it supports."""

    @abstractmethod
    async def generate_text(
        self,
        prompt: str,
        model: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> str:
        """Generate text response from an LLM."""
        ...

    @abstractmethod
    async def generate_image(
        self,
        prompt: str,
        model: str,
        width: int = 1920,
        height: int = 1080,
        num_images: int = 1,
        **kwargs: Any,
    ) -> bytes:
        """Generate an image from a text prompt. Returns image bytes (PNG)."""
        ...

    @abstractmethod
    async def generate_video(
        self,
        prompt: str,
        model: str,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        image: Optional[bytes] = None,
        **kwargs: Any,
    ) -> bytes:
        """Generate a video clip from text (or image-to-video). Returns video bytes (MP4)."""
        ...

    @abstractmethod
    async def generate_speech(
        self,
        text: str,
        model: str,
        voice: str = "Kore",
        language: str = "en-US",
        speaking_rate: float = 1.0,
        **kwargs: Any,
    ) -> bytes:
        """Generate speech audio from text. Returns audio bytes (WAV/MP3)."""
        ...

    @abstractmethod
    def supports(self, capability: ModelCapability) -> bool:
        """Check if this provider supports a specific capability."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name for logging and routing."""
        ...
