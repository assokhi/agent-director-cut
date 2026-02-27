"""
Feedback & HITL domain models.

Models for the human-in-the-loop feedback system.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ActionType(str, Enum):
    """Feedback actions the user can take."""
    ACCEPT = "accept"
    REJECT = "reject"
    MODIFY = "modify"
    TERMINATE = "terminate"
    PAUSE = "pause"


class FeedbackAction(BaseModel):
    """A single feedback action from the user."""
    action: ActionType
    reason: Optional[str] = None
    details: Optional[str] = None
    modifications: Optional[dict[str, Any]] = None
    target_scene: Optional[int] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FeedbackHistory(BaseModel):
    """Complete feedback history for a session."""
    session_id: str
    actions: list[FeedbackAction] = Field(default_factory=list)
    total_iterations: int = 0

    def add(self, action: FeedbackAction) -> None:
        self.actions.append(action)
        self.total_iterations += 1

    @property
    def last_action(self) -> Optional[FeedbackAction]:
        return self.actions[-1] if self.actions else None

    @property
    def rejection_reasons(self) -> list[str]:
        return [a.reason for a in self.actions if a.action == ActionType.REJECT and a.reason]

    @property
    def modification_patterns(self) -> list[dict[str, Any]]:
        return [
            a.modifications
            for a in self.actions
            if a.action == ActionType.MODIFY and a.modifications
        ]


class CostEstimate(BaseModel):
    """Pre-generation cost estimate shown to user before expensive operations."""
    text: float = 0.05
    images: float = 0.0
    audio: float = 0.0
    video: float = 0.0
    storage: float = 0.01
    total: float = 0.0

    def compute_total(self) -> float:
        self.total = self.text + self.images + self.audio + self.video + self.storage
        return self.total

    def to_breakdown(self) -> dict[str, str]:
        return {
            "text_generation": f"${self.text:.2f}",
            "image_generation": f"${self.images:.2f}",
            "audio_narration": f"${self.audio:.2f}",
            "video_generation": f"${self.video:.2f}",
            "storage": f"${self.storage:.2f}",
            "total": f"${self.total:.2f}",
        }

    @classmethod
    def estimate_for_scenes(cls, num_scenes: int, clip_duration: int = 8) -> CostEstimate:
        """Estimate cost based on number of scenes."""
        est = cls(
            text=0.05,
            images=0.04 * num_scenes,
            audio=0.01 * num_scenes,
            video=0.40 * clip_duration * num_scenes,
            storage=0.01,
        )
        est.compute_total()
        return est


class ErrorAction(BaseModel):
    """An action option presented to the user when an error occurs."""
    id: str
    label: str
    description: str = ""


class ErrorActionEvent(BaseModel):
    """Error event with user-choice actions after auto-retries exhaust."""
    code: str
    message: str
    scene: Optional[int] = None
    failed_capability: str = ""
    actions: list[ErrorAction] = Field(default_factory=list)
    auto_resolved: bool = False
