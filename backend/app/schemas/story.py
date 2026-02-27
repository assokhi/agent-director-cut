"""
Story & Script domain models.

Core Pydantic schemas for story generation pipeline.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TransitionType(str, Enum):
    """Video transition types supported by FFmpeg xfade."""
    FADE = "fade"
    WIPE_LEFT = "wipeleft"
    SLIDE_RIGHT = "slideright"
    DISSOLVE = "dissolve"
    NONE = "none"


class VoiceConfig(BaseModel):
    """Per-scene voice configuration for TTS."""
    voice_name: str = "Kore"
    language: str = "en-US"
    speaking_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: float = Field(default=0.0, ge=-20.0, le=20.0)
    speaker_id: Optional[str] = None  # For multi-speaker support


class BackgroundContext(BaseModel):
    """Persistent story context carried across all scenes for visual/narrative consistency."""
    theme: str = ""
    color_palette: list[str] = Field(default_factory=list)
    tone: str = ""
    visual_style: str = ""
    story_summary_so_far: str = ""
    character_descriptions: dict[str, str] = Field(default_factory=dict)
    setting_description: str = ""


class Scene(BaseModel):
    """A single scene in the story — generates one video clip + one image + one audio segment."""
    number: int = Field(ge=1)
    title: str = ""
    narration_text: str = ""
    visual_description: str = ""
    video_prompt: str = ""
    image_prompt: str = ""
    duration_seconds: int = Field(default=8, ge=1, le=30)
    transition: TransitionType = TransitionType.FADE
    voice_config: VoiceConfig = Field(default_factory=VoiceConfig)

    # Generated asset references (populated after generation)
    image_url: Optional[str] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None


class StoryScript(BaseModel):
    """Complete story script output from the Director Agent."""
    title: str
    theme: str = ""
    genre: str = ""
    target_audience: str = ""
    total_duration: int = 0  # Computed from scenes
    aspect_ratio: str = "16:9"
    scenes: list[Scene] = Field(default_factory=list)
    background_context: BackgroundContext = Field(default_factory=BackgroundContext)

    def compute_duration(self) -> int:
        """Calculate total story duration from scene durations."""
        self.total_duration = sum(s.duration_seconds for s in self.scenes)
        return self.total_duration

    @property
    def scene_count(self) -> int:
        return len(self.scenes)


class IntakeQuestion(BaseModel):
    """A smart question asked by the Intake Agent."""
    id: str
    text: str
    options: list[IntakeOption] = Field(default_factory=list)
    required: bool = True
    category: str = ""  # theme, style, voice, etc.


class IntakeOption(BaseModel):
    """An option for an intake question."""
    label: str
    value: str
    description: str = ""
    is_custom: bool = False
    is_auto: bool = False


# Fix forward reference
IntakeQuestion.model_rebuild()


class QuestionSet(BaseModel):
    """Set of intake questions to present to the user."""
    questions: list[IntakeQuestion] = Field(default_factory=list)
    extracted_context: dict[str, str] = Field(default_factory=dict)  # Already known info


class FullContext(BaseModel):
    """Complete context after intake — ready for script generation."""
    original_prompt: str
    theme: str = ""
    visual_style: str = ""
    color_palette: list[str] = Field(default_factory=list)
    tone: str = ""
    voice: str = "Kore"
    target_duration: int = 30
    aspect_ratio: str = "16:9"
    num_scenes: int = 4
    additional_instructions: str = ""
    user_answers: dict[str, str] = Field(default_factory=dict)
