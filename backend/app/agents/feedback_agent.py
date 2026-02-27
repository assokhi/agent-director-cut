"""
Feedback Agent — Human-in-the-Loop feedback processing.

Manages feedback collection, modification planning, and self-learning
from user rejection/modification patterns.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from app.schemas.feedback import ActionType, FeedbackAction, FeedbackHistory

logger = logging.getLogger(__name__)


class FeedbackStore:
    """Stores and analyzes feedback for self-learning prompt improvement."""

    def __init__(self):
        self._sessions: dict[str, FeedbackHistory] = {}

    def get_history(self, session_id: str) -> FeedbackHistory:
        """Get or create feedback history for a session."""
        if session_id not in self._sessions:
            self._sessions[session_id] = FeedbackHistory(session_id=session_id)
        return self._sessions[session_id]

    async def record_feedback(self, session_id: str, feedback: FeedbackAction) -> None:
        """Record a feedback action."""
        history = self.get_history(session_id)
        history.add(feedback)
        logger.info(
            "Recorded feedback: session=%s action=%s scene=%s",
            session_id, feedback.action, feedback.target_scene,
        )

    async def get_improvement_context(self, session_id: str) -> str:
        """Build prompt enhancement based on past feedback for self-learning."""
        history = self.get_history(session_id)

        parts: list[str] = []

        # Extract rejection patterns
        rejections = history.rejection_reasons
        if rejections:
            parts.append(f"AVOID (user previously rejected): {', '.join(rejections)}")

        # Extract modification patterns
        modifications = history.modification_patterns
        if modifications:
            mod_descriptions = []
            for mod in modifications:
                if isinstance(mod, dict):
                    for key, value in mod.items():
                        mod_descriptions.append(f"{key}: {value}")
            if mod_descriptions:
                parts.append(f"USER PREFERENCES: {', '.join(mod_descriptions)}")

        return "\n".join(parts) if parts else ""


class FeedbackAgent:
    """Processes HITL feedback and determines regeneration scope."""

    def __init__(self, feedback_store: Optional[FeedbackStore] = None):
        self._store = feedback_store or FeedbackStore()

    async def process_feedback(
        self,
        session_id: str,
        feedback: FeedbackAction,
    ) -> dict[str, Any]:
        """Process feedback and return action plan.

        Returns:
            dict with keys:
            - action: "finalize" | "regenerate_all" | "regenerate_scene" | "pause" | "terminate"
            - target_scenes: list of scene numbers to regenerate (if applicable)
            - modifications: dict of modifications to apply
            - improvement_context: prompt enhancement from past feedback
        """
        await self._store.record_feedback(session_id, feedback)
        improvement = await self._store.get_improvement_context(session_id)

        if feedback.action == ActionType.ACCEPT:
            return {"action": "finalize", "improvement_context": improvement}

        elif feedback.action == ActionType.TERMINATE:
            return {"action": "terminate", "improvement_context": improvement}

        elif feedback.action == ActionType.PAUSE:
            return {"action": "pause", "improvement_context": improvement}

        elif feedback.action == ActionType.REJECT:
            return {
                "action": "regenerate_all",
                "reason": feedback.reason,
                "improvement_context": improvement,
            }

        elif feedback.action == ActionType.MODIFY:
            target_scenes = (
                [feedback.target_scene]
                if feedback.target_scene
                else []
            )
            return {
                "action": "regenerate_scene" if target_scenes else "regenerate_all",
                "target_scenes": target_scenes,
                "modifications": feedback.modifications or {},
                "details": feedback.details,
                "improvement_context": improvement,
            }

        return {"action": "unknown", "improvement_context": improvement}

    def should_suggest_restart(self, session_id: str, max_iterations: int = 5) -> bool:
        """Check if too many iterations suggest the user should start fresh."""
        history = self._store.get_history(session_id)
        return history.total_iterations >= max_iterations


# =============================================================================
# Circuit Breaker — prevents cascading failures from flaky external APIs
# =============================================================================

class CircuitBreaker:
    """Circuit breaker pattern for external API calls."""

    def __init__(self, failure_threshold: int = 5, reset_timeout: int = 60):
        self.failures = 0
        self.threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state = "CLOSED"  # CLOSED → OPEN → HALF_OPEN
        self.last_failure: Optional[float] = None

    async def call(self, func, *args, **kwargs):
        """Execute func through the circuit breaker."""
        if self.state == "OPEN":
            if self.last_failure and (time.time() - self.last_failure) > self.reset_timeout:
                self.state = "HALF_OPEN"
            else:
                from app.core.errors import CircuitOpenError
                raise CircuitOpenError("API temporarily unavailable")

        try:
            result = await func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failures = 0
            return result
        except Exception as e:
            self.failures += 1
            self.last_failure = time.time()
            if self.failures >= self.threshold:
                self.state = "OPEN"
                logger.warning("Circuit breaker opened after %d failures", self.failures)
            raise


# =============================================================================
# Error Action Handler — auto-retry then user-choice degradation
# =============================================================================

RETRY_CONFIG = {
    "gemini_text":    {"max_retries": 3, "base_delay": 1, "max_delay": 30},
    "imagen":         {"max_retries": 3, "base_delay": 2, "max_delay": 60},
    "veo":            {"max_retries": 2, "base_delay": 5, "max_delay": 120},
    "tts":            {"max_retries": 3, "base_delay": 1, "max_delay": 30},
    "gcs_upload":     {"max_retries": 3, "base_delay": 1, "max_delay": 15},
    "ffmpeg":         {"max_retries": 2, "base_delay": 2, "max_delay": 30},
}

# Per-capability available error actions
ERROR_ACTIONS = {
    "video": [
        {"id": "retry", "label": "🔄 Retry", "description": "Try generating again"},
        {"id": "retry_simpler", "label": "🔄 Retry (simpler)", "description": "Retry with shorter prompt"},
        {"id": "skip", "label": "⏭️ Skip Scene", "description": "Skip this scene"},
        {"id": "degrade", "label": "🖼️ Use Image Instead", "description": "Use still image slideshow"},
        {"id": "abort", "label": "⛔ Stop Generation", "description": "Finalize with completed content"},
    ],
    "image": [
        {"id": "retry", "label": "🔄 Retry", "description": "Try generating again"},
        {"id": "retry_simpler", "label": "🔄 Retry (simpler)", "description": "Retry with simpler prompt"},
        {"id": "skip", "label": "⏭️ Skip Scene", "description": "Skip this scene"},
        {"id": "abort", "label": "⛔ Stop Generation", "description": "Stop generation"},
    ],
    "tts": [
        {"id": "retry", "label": "🔄 Retry", "description": "Try generating again"},
        {"id": "skip", "label": "🔇 Silent Scene", "description": "Continue without audio"},
        {"id": "abort", "label": "⛔ Stop Generation", "description": "Stop generation"},
    ],
    "ffmpeg": [
        {"id": "retry", "label": "🔄 Retry", "description": "Try stitching again"},
        {"id": "degrade", "label": "📎 Simple Concat", "description": "Concatenate without transitions"},
        {"id": "abort", "label": "⛔ Download Clips", "description": "Download individual clips"},
    ],
}


class ErrorActionHandler:
    """Handles failures with auto-retry, then user-choice degradation."""

    def get_actions_for_capability(self, capability: str) -> list[dict[str, str]]:
        """Get available user actions for a failed capability."""
        return ERROR_ACTIONS.get(capability, ERROR_ACTIONS["image"])

    def get_retry_config(self, capability: str) -> dict[str, int]:
        """Get retry configuration for a capability."""
        return RETRY_CONFIG.get(capability, RETRY_CONFIG["gemini_text"])
