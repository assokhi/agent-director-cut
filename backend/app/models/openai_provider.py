"""
OpenAI Model Provider — Fallback implementation.

Supports: Text (GPT-4o), Image (DALL-E 3), Speech (TTS-1). No video support.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.core.errors import (
    AudioGenerationError,
    ImageGenerationError,
    ProviderAuthError,
    ProviderError,
    ProviderNotSupportedError,
    ProviderRateLimitError,
    VideoGenerationError,
)
from app.models.provider import ModelCapability, ModelProvider

logger = logging.getLogger(__name__)


class OpenAIProvider(ModelProvider):
    """OpenAI provider — text, image, and speech. No video generation."""

    _SUPPORTED = {
        ModelCapability.TEXT,
        ModelCapability.IMAGE_GEN,
        ModelCapability.TTS,
        ModelCapability.VISION,
    }

    def __init__(self, api_key: str = ""):
        self._api_key = api_key
        self._client = None

    def _ensure_client(self) -> Any:
        """Lazy-initialize the OpenAI client."""
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(api_key=self._api_key)
            except ImportError:
                raise ProviderError(
                    "openai package not installed. Install with: pip install openai",
                    provider="openai",
                )
        return self._client

    async def generate_text(
        self,
        prompt: str,
        model: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> str:
        """Generate text using GPT models."""
        client = self._ensure_client()
        try:
            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            messages.append({"role": "user", "content": prompt})

            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str or "429" in error_str:
                raise ProviderRateLimitError(f"OpenAI rate limit: {e}", provider="openai")
            if "api key" in error_str or "401" in error_str:
                raise ProviderAuthError(f"OpenAI auth error: {e}", provider="openai")
            raise ProviderError(f"OpenAI text generation failed: {e}", provider="openai")

    async def generate_image(
        self,
        prompt: str,
        model: str,
        width: int = 1920,
        height: int = 1080,
        num_images: int = 1,
        **kwargs: Any,
    ) -> bytes:
        """Generate image using DALL-E 3."""
        client = self._ensure_client()
        try:
            # Map dimensions to DALL-E supported sizes
            if width > height:
                size = "1792x1024"
            elif height > width:
                size = "1024x1792"
            else:
                size = "1024x1024"

            response = await client.images.generate(
                model=model,
                prompt=prompt,
                n=1,
                size=size,
                response_format="b64_json",
            )

            import base64
            image_data = response.data[0].b64_json
            return base64.b64decode(image_data)
        except Exception as e:
            raise ImageGenerationError(f"DALL-E generation failed: {e}")

    async def generate_video(
        self,
        prompt: str,
        model: str,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        image: Optional[bytes] = None,
        **kwargs: Any,
    ) -> bytes:
        """OpenAI does not support video generation."""
        raise ProviderNotSupportedError(
            "OpenAI does not support video generation. Use Gemini/Veo.",
            provider="openai",
        )

    async def generate_speech(
        self,
        text: str,
        model: str,
        voice: str = "alloy",
        language: str = "en-US",
        speaking_rate: float = 1.0,
        **kwargs: Any,
    ) -> bytes:
        """Generate speech using OpenAI TTS."""
        client = self._ensure_client()
        try:
            # Map to OpenAI TTS voices
            openai_voices = {"alloy", "echo", "fable", "onyx", "nova", "shimmer"}
            tts_voice = voice if voice in openai_voices else "alloy"

            response = await client.audio.speech.create(
                model=model if model.startswith("openai-") else "tts-1",
                voice=tts_voice,
                input=text,
                speed=speaking_rate,
            )
            return response.content
        except Exception as e:
            raise AudioGenerationError(f"OpenAI TTS failed: {e}")

    def supports(self, capability: ModelCapability) -> bool:
        return capability in self._SUPPORTED

    @property
    def name(self) -> str:
        return "openai"
