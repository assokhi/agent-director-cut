"""
Gemini Model Provider — Full implementation.

Supports: Text (GenAI), Image (Imagen 3 via Vertex AI), Video (Veo 3.1), TTS (Gemini Flash).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from app.core.errors import (
    AudioGenerationError,
    ImageGenerationError,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    VideoGenerationError,
)
from app.models.provider import ModelCapability, ModelProvider

logger = logging.getLogger(__name__)


class GeminiProvider(ModelProvider):
    """Full Gemini/Vertex AI provider supporting all capabilities."""

    _SUPPORTED = {
        ModelCapability.TEXT,
        ModelCapability.IMAGE_GEN,
        ModelCapability.VIDEO_GEN,
        ModelCapability.TTS,
        ModelCapability.VISION,
    }

    def __init__(self, api_key: str = "", project_id: str = "", region: str = "us-central1"):
        self._api_key = api_key
        self._project_id = project_id
        self._region = region
        self._genai_client = None
        self._imagen_client = None
        self._veo_client = None

    def _ensure_genai_client(self) -> Any:
        """Lazy-initialize the GenAI client."""
        if self._genai_client is None:
            try:
                from google import genai
                self._genai_client = genai.Client(api_key=self._api_key)
            except ImportError:
                raise ProviderError("google-genai package not installed", provider="gemini")
            except Exception as e:
                raise ProviderAuthError(f"Failed to init Gemini client: {e}", provider="gemini")
        return self._genai_client

    async def generate_text(
        self,
        prompt: str,
        model: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> str:
        """Generate text using Gemini models via GenAI SDK."""
        client = self._ensure_genai_client()
        try:
            config = {
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }
            if system_instruction:
                config["system_instruction"] = system_instruction

            response = await asyncio.to_thread(
                client.models.generate_content,
                model=model,
                contents=prompt,
                config=config,
            )
            return response.text or ""
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str or "429" in error_str:
                raise ProviderRateLimitError(f"Gemini rate limit: {e}", provider="gemini")
            if "api key" in error_str or "401" in error_str or "403" in error_str:
                raise ProviderAuthError(f"Gemini auth error: {e}", provider="gemini")
            raise ProviderError(f"Gemini text generation failed: {e}", provider="gemini")

    async def generate_image(
        self,
        prompt: str,
        model: str,
        width: int = 1920,
        height: int = 1080,
        num_images: int = 1,
        **kwargs: Any,
    ) -> bytes:
        """Generate image using Imagen 3 via Vertex AI."""
        try:
            from google import genai
            from google.genai.types import GenerateImagesConfig

            client = self._ensure_genai_client()

            response = await asyncio.to_thread(
                client.models.generate_images,
                model=model,
                prompt=prompt,
                config=GenerateImagesConfig(
                    number_of_images=num_images,
                    aspect_ratio=kwargs.get("aspect_ratio", "16:9"),
                ),
            )

            if response.generated_images:
                image = response.generated_images[0]
                return image.image.image_bytes
            raise ImageGenerationError("No images returned from Imagen")

        except ImageGenerationError:
            raise
        except Exception as e:
            error_str = str(e).lower()
            if "safety" in error_str or "blocked" in error_str:
                raise ImageGenerationError(
                    f"Image blocked by safety filter: {e}",
                    scene_number=kwargs.get("scene_number"),
                )
            raise ImageGenerationError(f"Imagen generation failed: {e}")

    async def generate_video(
        self,
        prompt: str,
        model: str,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        image: Optional[bytes] = None,
        **kwargs: Any,
    ) -> bytes:
        """Generate video using Veo 3.1 via Vertex AI."""
        try:
            from google import genai
            from google.genai.types import GenerateVideosConfig

            client = self._ensure_genai_client()

            config = GenerateVideosConfig(
                aspect_ratio=aspect_ratio,
                duration_seconds=duration_seconds,
            )

            gen_kwargs: dict[str, Any] = {
                "model": model,
                "prompt": prompt,
                "config": config,
            }

            if image:
                from google.genai.types import Image
                gen_kwargs["image"] = Image(image_bytes=image)

            # Veo generation is async — returns an operation
            operation = await asyncio.to_thread(
                client.models.generate_videos,
                **gen_kwargs,
            )

            # Poll for completion (Veo can take 2-5 minutes)
            logger.info("Veo video generation started, waiting for completion...")
            result = await asyncio.to_thread(operation.result)

            if result.generated_videos:
                video = result.generated_videos[0]
                return video.video.video_bytes
            raise VideoGenerationError("No video returned from Veo")

        except VideoGenerationError:
            raise
        except Exception as e:
            error_str = str(e).lower()
            if "timeout" in error_str:
                raise VideoGenerationError(
                    f"Veo video generation timed out: {e}",
                    scene_number=kwargs.get("scene_number"),
                )
            if "safety" in error_str or "blocked" in error_str:
                raise VideoGenerationError(
                    f"Video blocked by safety filter: {e}",
                    scene_number=kwargs.get("scene_number"),
                )
            raise VideoGenerationError(f"Veo generation failed: {e}")

    async def generate_speech(
        self,
        text: str,
        model: str,
        voice: str = "Kore",
        language: str = "en-US",
        speaking_rate: float = 1.0,
        **kwargs: Any,
    ) -> bytes:
        """Generate speech using Gemini Flash TTS."""
        try:
            from google import genai
            from google.genai.types import SpeechConfig, VoiceConfig

            client = self._ensure_genai_client()

            response = await asyncio.to_thread(
                client.models.generate_content,
                model=model,
                contents=text,
                config={
                    "response_modalities": ["AUDIO"],
                    "speech_config": SpeechConfig(
                        voice_config=VoiceConfig(
                            prebuilt_voice_config={"voice_name": voice}
                        )
                    ),
                },
            )

            if response.candidates and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, "inline_data") and part.inline_data:
                        return part.inline_data.data
            raise AudioGenerationError("No audio returned from TTS")

        except AudioGenerationError:
            raise
        except Exception as e:
            raise AudioGenerationError(f"Gemini TTS failed: {e}")

    def supports(self, capability: ModelCapability) -> bool:
        return capability in self._SUPPORTED

    @property
    def name(self) -> str:
        return "gemini"
