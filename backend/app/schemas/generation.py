"""
Generation request/response and streaming event models.

Defines the WebSocket streaming protocol between backend and frontend.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# --- Event Types ---

class EventType(str, Enum):
    """Server → Client streaming event types."""
    QUESTION = "question"
    SCRIPT = "script"
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO_CLIP = "video_clip"
    FINAL_VIDEO = "final_video"
    FEEDBACK_REQUEST = "feedback_request"
    COST_CONFIRMATION = "cost_confirmation"
    STATUS = "status"
    ERROR = "error"
    ERROR_ACTION = "error_action"


class ClientMessageType(str, Enum):
    """Client → Server message types."""
    START = "start"
    ANSWERS = "answers"
    FEEDBACK = "feedback"
    RESUME = "resume"
    ERROR_RESPONSE = "error_response"
    COST_RESPONSE = "cost_response"


# --- Stream Events (Server → Client) ---

class StreamEvent(BaseModel):
    """A single streaming event sent to the frontend via WebSocket."""
    type: EventType
    scene_number: Optional[int] = None
    data: Any = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_ws_message(self) -> dict[str, Any]:
        """Serialize for WebSocket transmission."""
        msg: dict[str, Any] = {"type": self.type.value}
        if self.scene_number is not None:
            msg["scene"] = self.scene_number
        if self.data is not None:
            msg["data"] = self.data
        return msg


# --- Client Messages (Client → Server) ---

class StartMessage(BaseModel):
    """Client start generation request."""
    type: str = "start"
    prompt: str
    session_id: Optional[str] = None  # For resuming


class AnswersMessage(BaseModel):
    """Client answers to intake questions."""
    type: str = "answers"
    data: dict[str, str]


class FeedbackMessage(BaseModel):
    """Client feedback submission."""
    type: str = "feedback"
    action: str
    details: Optional[str] = None
    target_scene: Optional[int] = None


class ResumeMessage(BaseModel):
    """Client session resume request."""
    type: str = "resume"
    session_id: str


class ErrorResponseMessage(BaseModel):
    """Client response to an error action prompt."""
    type: str = "error_response"
    action: str  # retry | retry_simpler | skip | degrade | abort
    scene: Optional[int] = None


class CostResponseMessage(BaseModel):
    """Client response to cost confirmation."""
    type: str = "cost_response"
    confirmed: bool = False


# --- Generation Request/Response ---

class GenerationRequest(BaseModel):
    """REST API generation request (alternative to WebSocket)."""
    prompt: str
    session_id: Optional[str] = None
    options: dict[str, Any] = Field(default_factory=dict)


class GenerationResponse(BaseModel):
    """REST API generation response."""
    session_id: str
    status: str
    message: str = ""
    assets: dict[str, Any] = Field(default_factory=dict)


# --- Asset References ---

class GeneratedAsset(BaseModel):
    """Reference to a generated asset stored in GCS."""
    asset_type: str  # "image", "audio", "video", "final_video"
    scene_number: Optional[int] = None
    url: str = ""
    gcs_path: str = ""
    duration: Optional[float] = None
    size_bytes: Optional[int] = None
    mime_type: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class VideoClip(BaseModel):
    """A generated video clip with last-frame data for continuation."""
    scene_number: int
    video_bytes: Optional[bytes] = None  # Raw bytes (not serialized over WS)
    video_url: str = ""
    last_frame: Optional[bytes] = None  # Last frame for Veo continuation
    duration: float = 8.0
    gcs_url: str = ""
