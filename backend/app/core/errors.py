"""
Error hierarchy for the Creative Director application.

All custom exceptions inherit from CreativeDirectorError.
"""

from __future__ import annotations

from typing import Any, Optional


class CreativeDirectorError(Exception):
    """Base exception for all Creative Director errors."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


# --- Generation Errors ---

class GenerationError(CreativeDirectorError):
    """Error during content generation (text, image, video, audio)."""

    def __init__(
        self,
        message: str,
        capability: str = "unknown",
        scene_number: Optional[int] = None,
        **kwargs: Any,
    ):
        super().__init__(message, details={"capability": capability, "scene": scene_number, **kwargs})
        self.capability = capability
        self.scene_number = scene_number


class ImageGenerationError(GenerationError):
    """Error generating images with Imagen 3."""

    def __init__(self, message: str, scene_number: Optional[int] = None, **kwargs: Any):
        super().__init__(message, capability="image", scene_number=scene_number, **kwargs)


class VideoGenerationError(GenerationError):
    """Error generating video with Veo 3.1."""

    def __init__(self, message: str, scene_number: Optional[int] = None, **kwargs: Any):
        super().__init__(message, capability="video", scene_number=scene_number, **kwargs)


class AudioGenerationError(GenerationError):
    """Error generating audio/speech with TTS."""

    def __init__(self, message: str, scene_number: Optional[int] = None, **kwargs: Any):
        super().__init__(message, capability="audio", scene_number=scene_number, **kwargs)


class ScriptGenerationError(GenerationError):
    """Error generating story script."""

    def __init__(self, message: str, **kwargs: Any):
        super().__init__(message, capability="script", **kwargs)


# --- Provider Errors ---

class ProviderError(CreativeDirectorError):
    """Error from a model provider (Gemini, OpenAI, Ollama)."""

    def __init__(self, message: str, provider: str = "unknown", **kwargs: Any):
        super().__init__(message, details={"provider": provider, **kwargs})
        self.provider = provider


class ProviderNotSupportedError(ProviderError):
    """Provider doesn't support the requested capability."""
    pass


class ProviderRateLimitError(ProviderError):
    """Provider rate limit exceeded."""
    pass


class ProviderAuthError(ProviderError):
    """Invalid API key or credentials."""
    pass


# --- Infrastructure Errors ---

class StitchingError(CreativeDirectorError):
    """Error during FFmpeg video stitching."""
    pass


class StorageError(CreativeDirectorError):
    """Error uploading/downloading from cloud storage."""
    pass


class SessionError(CreativeDirectorError):
    """Error in session management (create, save, load, resume)."""
    pass


class SessionNotFoundError(SessionError):
    """Requested session does not exist."""
    pass


class SessionExpiredError(SessionError):
    """Session has expired and can no longer be resumed."""
    pass


# --- Circuit Breaker ---

class CircuitOpenError(CreativeDirectorError):
    """Circuit breaker is open — API temporarily unavailable."""

    def __init__(self, service: str = "unknown"):
        super().__init__(
            f"Circuit breaker open for {service} — service temporarily unavailable",
            details={"service": service},
        )
        self.service = service


# --- Budget/Cost Errors ---

class BudgetExceededError(CreativeDirectorError):
    """Generation budget exceeded for this session."""

    def __init__(self, estimated_cost: float, budget_limit: float):
        super().__init__(
            f"Estimated cost ${estimated_cost:.2f} exceeds budget ${budget_limit:.2f}",
            details={"estimated_cost": estimated_cost, "budget_limit": budget_limit},
        )
        self.estimated_cost = estimated_cost
        self.budget_limit = budget_limit


# --- Validation Errors ---

class ValidationError(CreativeDirectorError):
    """Input validation error."""
    pass


class PromptTooLongError(ValidationError):
    """User prompt exceeds maximum allowed length."""

    def __init__(self, length: int, max_length: int = 5000):
        super().__init__(
            f"Prompt length {length} exceeds maximum {max_length} characters",
            details={"length": length, "max_length": max_length},
        )
