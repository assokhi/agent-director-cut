"""
Unit tests — Provider Factory & Router.
"""

import pytest
from app.config import ModelConfig
from app.models.router import ProviderFactory, ProviderRouter
from app.models.provider import ModelCapability


class TestProviderFactory:
    """Test provider factory creates the correct provider types."""

    def test_create_gemini(self, config):
        provider = ProviderFactory.create("gemini", config)
        assert provider.name == "gemini"
        assert provider.supports(ModelCapability.TEXT)
        assert provider.supports(ModelCapability.IMAGE_GEN)
        assert provider.supports(ModelCapability.VIDEO_GEN)
        assert provider.supports(ModelCapability.TTS)

    def test_create_openai(self, config):
        provider = ProviderFactory.create("openai", config)
        assert provider.name == "openai"
        assert provider.supports(ModelCapability.TEXT)
        assert provider.supports(ModelCapability.IMAGE_GEN)
        assert not provider.supports(ModelCapability.VIDEO_GEN)

    def test_create_local(self, config):
        provider = ProviderFactory.create("local", config)
        assert provider.name == "local"
        assert provider.supports(ModelCapability.TEXT)
        assert not provider.supports(ModelCapability.IMAGE_GEN)

    def test_create_unknown_raises(self, config):
        from app.core.errors import ProviderError
        with pytest.raises(ProviderError):
            ProviderFactory.create("nonexistent", config)


class TestProviderRouter:
    """Test provider router dispatches to correct provider."""

    def test_supports_text(self, config):
        router = ProviderRouter(config)
        assert router.supports(ModelCapability.TEXT)

    def test_supports_video(self, config):
        router = ProviderRouter(config)
        assert router.supports(ModelCapability.VIDEO_GEN)
