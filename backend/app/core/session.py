"""
Session State Management — in-memory + GCS persistence for pause/resume.

Tracks the full state of each story generation session.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.feedback import FeedbackAction
from app.schemas.story import StoryScript

logger = logging.getLogger(__name__)


class SessionStatus(str, Enum):
    """Current status of a generation session."""
    IDLE = "idle"
    INTAKE = "intake"
    QUESTIONING = "questioning"
    SCRIPTING = "scripting"
    GENERATING = "generating"
    FEEDBACK_WAIT = "feedback_wait"
    MODIFYING = "modifying"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


class SessionState(BaseModel):
    """Complete state of a story generation session — serializable for pause/resume."""
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: SessionStatus = SessionStatus.IDLE
    prompt: str = ""
    context: dict[str, Any] = Field(default_factory=dict)
    script: Optional[StoryScript] = None
    generated_assets: dict[str, Any] = Field(default_factory=dict)
    current_scene: int = 0
    last_frame: Optional[bytes] = Field(default=None, exclude=True)  # Not serialized
    feedback_history: list[FeedbackAction] = Field(default_factory=list)
    iteration: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def update(self, **kwargs: Any) -> None:
        """Update session fields and timestamp."""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now(timezone.utc)

    def to_persistence_dict(self) -> dict[str, Any]:
        """Serialize for GCS persistence (excludes raw bytes)."""
        data = self.model_dump(mode="json", exclude={"last_frame"})
        return data


class SessionManager:
    """Manages session lifecycle — create, update, persist, resume."""

    def __init__(self, storage_service: Optional[Any] = None):
        self._sessions: dict[str, SessionState] = {}
        self._storage = storage_service  # For GCS persistence

    def create_session(self, prompt: str = "") -> SessionState:
        """Create a new session."""
        session = SessionState(prompt=prompt, status=SessionStatus.IDLE)
        self._sessions[session.session_id] = session
        logger.info("Created session: %s", session.session_id)
        return session

    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Get a session by ID."""
        return self._sessions.get(session_id)

    def update_session(self, session_id: str, **kwargs: Any) -> Optional[SessionState]:
        """Update session state."""
        session = self._sessions.get(session_id)
        if session:
            session.update(**kwargs)
            logger.debug("Updated session %s: %s", session_id, kwargs.keys())
        return session

    async def save_session(self, session_id: str) -> bool:
        """Persist session state to GCS for pause/resume."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        if self._storage:
            try:
                data = json.dumps(session.to_persistence_dict()).encode()
                await self._storage.upload(
                    data,
                    f"session_state.json",
                    session_id=session_id,
                    content_type="application/json",
                )
                logger.info("Saved session state to GCS: %s", session_id)
                return True
            except Exception as e:
                logger.error("Failed to save session %s: %s", session_id, e)
                return False
        return False

    async def resume_session(self, session_id: str) -> Optional[SessionState]:
        """Resume a paused session from GCS."""
        # First check in-memory
        if session_id in self._sessions:
            session = self._sessions[session_id]
            session.update(status=SessionStatus.FEEDBACK_WAIT)
            return session

        # Try loading from GCS
        if self._storage:
            try:
                data = await self._storage.download(
                    f"file:///tmp/creative-director/assets/sessions/{session_id}/session_state.json"
                )
                state_dict = json.loads(data.decode())
                session = SessionState(**state_dict)
                session.update(status=SessionStatus.FEEDBACK_WAIT)
                self._sessions[session_id] = session
                logger.info("Resumed session from GCS: %s", session_id)
                return session
            except Exception as e:
                logger.error("Failed to resume session %s: %s", session_id, e)
        return None

    def delete_session(self, session_id: str) -> bool:
        """Remove a session from memory."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    @property
    def active_session_count(self) -> int:
        """Count of active (non-completed, non-failed) sessions."""
        return sum(
            1
            for s in self._sessions.values()
            if s.status not in (SessionStatus.COMPLETED, SessionStatus.FAILED)
        )
