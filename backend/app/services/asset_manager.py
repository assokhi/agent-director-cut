"""
Asset Manager — tracks generated assets per session.

Manages the lifecycle of all generated content (images, audio, video clips, final video).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from app.schemas.generation import GeneratedAsset
from app.services.storage import StorageService

logger = logging.getLogger(__name__)


@dataclass
class SessionAssets:
    """All generated assets for a single session."""
    session_id: str
    images: dict[int, GeneratedAsset] = field(default_factory=dict)  # scene_number → asset
    audio: dict[int, GeneratedAsset] = field(default_factory=dict)
    video_clips: dict[int, GeneratedAsset] = field(default_factory=dict)
    final_video: Optional[GeneratedAsset] = None
    last_frames: dict[int, bytes] = field(default_factory=dict)  # scene_number → last frame bytes

    def get_scene_assets(self, scene_number: int) -> dict[str, Optional[GeneratedAsset]]:
        """Get all assets for a specific scene."""
        return {
            "image": self.images.get(scene_number),
            "audio": self.audio.get(scene_number),
            "video": self.video_clips.get(scene_number),
        }

    @property
    def total_assets(self) -> int:
        return len(self.images) + len(self.audio) + len(self.video_clips) + (
            1 if self.final_video else 0
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize for session persistence (excluding raw bytes)."""
        return {
            "session_id": self.session_id,
            "images": {k: v.model_dump() for k, v in self.images.items()},
            "audio": {k: v.model_dump() for k, v in self.audio.items()},
            "video_clips": {k: v.model_dump() for k, v in self.video_clips.items()},
            "final_video": self.final_video.model_dump() if self.final_video else None,
        }


class AssetManager:
    """Manages asset lifecycle — generation tracking, storage, cleanup."""

    def __init__(self, storage: StorageService):
        self._storage = storage
        self._sessions: dict[str, SessionAssets] = {}

    def get_or_create(self, session_id: str) -> SessionAssets:
        """Get or create asset tracker for a session."""
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionAssets(session_id=session_id)
        return self._sessions[session_id]

    async def store_image(
        self,
        session_id: str,
        scene_number: int,
        image_bytes: bytes,
    ) -> GeneratedAsset:
        """Store a generated image and track it."""
        filename = StorageService.generate_filename("png", f"scene_{scene_number}_image")
        url = await self._storage.upload(
            image_bytes, filename, session_id=session_id, content_type="image/png"
        )
        asset = GeneratedAsset(
            asset_type="image",
            scene_number=scene_number,
            url=url,
            size_bytes=len(image_bytes),
            mime_type="image/png",
        )
        self.get_or_create(session_id).images[scene_number] = asset
        logger.info("Stored image for session=%s scene=%d", session_id, scene_number)
        return asset

    async def store_audio(
        self,
        session_id: str,
        scene_number: int,
        audio_bytes: bytes,
        duration: Optional[float] = None,
    ) -> GeneratedAsset:
        """Store generated audio narration."""
        filename = StorageService.generate_filename("wav", f"scene_{scene_number}_audio")
        url = await self._storage.upload(
            audio_bytes, filename, session_id=session_id, content_type="audio/wav"
        )
        asset = GeneratedAsset(
            asset_type="audio",
            scene_number=scene_number,
            url=url,
            duration=duration,
            size_bytes=len(audio_bytes),
            mime_type="audio/wav",
        )
        self.get_or_create(session_id).audio[scene_number] = asset
        logger.info("Stored audio for session=%s scene=%d", session_id, scene_number)
        return asset

    async def store_video_clip(
        self,
        session_id: str,
        scene_number: int,
        video_bytes: bytes,
        last_frame: Optional[bytes] = None,
        duration: float = 8.0,
    ) -> GeneratedAsset:
        """Store a generated video clip and its last frame."""
        filename = StorageService.generate_filename("mp4", f"scene_{scene_number}_clip")
        url = await self._storage.upload(
            video_bytes, filename, session_id=session_id, content_type="video/mp4"
        )
        asset = GeneratedAsset(
            asset_type="video",
            scene_number=scene_number,
            url=url,
            duration=duration,
            size_bytes=len(video_bytes),
            mime_type="video/mp4",
        )
        session_assets = self.get_or_create(session_id)
        session_assets.video_clips[scene_number] = asset
        if last_frame:
            session_assets.last_frames[scene_number] = last_frame
        logger.info("Stored video clip for session=%s scene=%d", session_id, scene_number)
        return asset

    async def store_final_video(
        self,
        session_id: str,
        video_bytes: bytes,
        duration: float = 0.0,
    ) -> GeneratedAsset:
        """Store the final stitched video."""
        filename = StorageService.generate_filename("mp4", "final")
        url = await self._storage.upload(
            video_bytes, filename, session_id=session_id, content_type="video/mp4"
        )
        asset = GeneratedAsset(
            asset_type="final_video",
            url=url,
            duration=duration,
            size_bytes=len(video_bytes),
            mime_type="video/mp4",
        )
        self.get_or_create(session_id).final_video = asset
        logger.info("Stored final video for session=%s (%d bytes)", session_id, len(video_bytes))
        return asset

    async def cleanup_session(self, session_id: str) -> None:
        """Remove all assets for a session from memory (storage cleanup is separate)."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info("Cleaned up assets for session=%s", session_id)
