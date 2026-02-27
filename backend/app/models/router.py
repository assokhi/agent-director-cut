"""
Provider Router & Factory — Multi-provider dispatch.

Routes each capability to the correct provider based on model config.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.config import ModelConfig
from app.core.errors import ProviderError
from app.models.provider import ModelCapability, ModelProvider

logger = logging.getLogger(__name__)


class ProviderFactory:
    """Factory to create provider instances by name."""

    @staticmethod
    def create(provider_name: str, config: ModelConfig) -> ModelProvider:
        """Create a ModelProvider instance for the given provider name."""
        if provider_name == "gemini":
            from app.models.gemini_provider import GeminiProvider
            return GeminiProvider(
                api_key=config.gemini_api_key,
                project_id=config.gcp_project_id,
                region=config.gcp_region,
            )
        elif provider_name == "openai":
            from app.models.openai_provider import OpenAIProvider
            return OpenAIProvider(api_key=config.openai_api_key)
        elif provider_name == "local":
            from app.models.local_provider import LocalProvider
            return LocalProvider(base_url=config.ollama_base_url)
        else:
            raise ProviderError(f"Unknown provider: {provider_name}", provider=provider_name)


class ProviderRouter:
    """Routes each capability to the correct provider based on model config."""

    def __init__(self, config: ModelConfig):
        self.config = config
        self._providers: dict[str, ModelProvider] = {}

    def _get_provider(self, model_name: str) -> ModelProvider:
        """Get or create the provider for a given model name."""
        provider_name = self.config.get_provider_for_model(model_name)
        if provider_name not in self._providers:
            self._providers[provider_name] = ProviderFactory.create(provider_name, self.config)
            logger.info("Initialized provider: %s for model: %s", provider_name, model_name)
        return self._providers[provider_name]

    async def generate_text(
        self,
        prompt: str,
        purpose: str = "director",
        system_instruction: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Generate text — routes to director or script model based on purpose."""
        model = (
            self.config.director_model
            if purpose == "director"
            else self.config.script_model
        )
        provider = self._get_provider(model)
        return await provider.generate_text(
            prompt, model=model, system_instruction=system_instruction, **kwargs
        )

    async def generate_image(self, prompt: str, **kwargs: Any) -> bytes:
        """Generate image — routes to configured image model."""
        model = self.config.image_model
        provider = self._get_provider(model)
        return await provider.generate_image(prompt, model=model, **kwargs)

    async def generate_video(
        self,
        prompt: str,
        image: Optional[bytes] = None,
        **kwargs: Any,
    ) -> bytes:
        """Generate video — routes to configured video model."""
        model = self.config.video_model
        provider = self._get_provider(model)
        return await provider.generate_video(prompt, model=model, image=image, **kwargs)

    async def generate_speech(self, text: str, **kwargs: Any) -> bytes:
        """Generate speech — routes to configured TTS model."""
        model = self.config.tts_model
        provider = self._get_provider(model)
        return await provider.generate_speech(text, model=model, **kwargs)

    def supports(self, capability: ModelCapability) -> bool:
        """Check if the configured provider for a capability supports it."""
        model_map = {
            ModelCapability.TEXT: self.config.director_model,
            ModelCapability.IMAGE_GEN: self.config.image_model,
            ModelCapability.VIDEO_GEN: self.config.video_model,
            ModelCapability.TTS: self.config.tts_model,
            ModelCapability.VISION: self.config.vision_model,
        }
        model = model_map.get(capability, self.config.director_model)
        provider = self._get_provider(model)
        return provider.supports(capability)
