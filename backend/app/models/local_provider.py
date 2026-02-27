"""
Local Model Provider — Ollama wrapper for offline development.

Supports: Text only. All other capabilities raise ProviderNotSupportedError.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.core.errors import ProviderError, ProviderNotSupportedError
from app.models.provider import ModelCapability, ModelProvider

logger = logging.getLogger(__name__)


class LocalProvider(ModelProvider):
    """Ollama local LLM provider — text generation only."""

    _SUPPORTED = {ModelCapability.TEXT}

    def __init__(self, base_url: str = "http://localhost:11434"):
        self._base_url = base_url

    async def generate_text(
        self,
        prompt: str,
        model: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> str:
        """Generate text using Ollama local LLM."""
        try:
            import httpx

            # Strip "ollama/" prefix from model name
            ollama_model = model.removeprefix("ollama/")

            payload: dict[str, Any] = {
                "model": ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }
            if system_instruction:
                payload["system"] = system_instruction

            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self._base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data.get("response", "")
        except ImportError:
            raise ProviderError(
                "httpx package not installed for Ollama provider",
                provider="local",
            )
        except Exception as e:
            raise ProviderError(
                f"Ollama text generation failed: {e}. Is Ollama running at {self._base_url}?",
                provider="local",
            )

    async def generate_image(self, prompt: str, model: str, **kwargs: Any) -> bytes:
        raise ProviderNotSupportedError(
            "Local provider does not support image generation", provider="local"
        )

    async def generate_video(self, prompt: str, model: str, **kwargs: Any) -> bytes:
        raise ProviderNotSupportedError(
            "Local provider does not support video generation", provider="local"
        )

    async def generate_speech(self, text: str, model: str, **kwargs: Any) -> bytes:
        raise ProviderNotSupportedError(
            "Local provider does not support speech generation", provider="local"
        )

    def supports(self, capability: ModelCapability) -> bool:
        return capability in self._SUPPORTED

    @property
    def name(self) -> str:
        return "local"
