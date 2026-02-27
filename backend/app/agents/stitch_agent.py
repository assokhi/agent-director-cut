"""
Stitch Agent — ADK agent wrapping the FFmpeg stitching service.

Orchestrates clip concatenation with transitions and audio muxing.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.services.video_stitcher import StitchResult, TransitionConfig, VideoStitcher

logger = logging.getLogger(__name__)


class StitchAgent:
    """ADK agent for video stitching operations."""

    def __init__(
        self,
        transition_type: str = "fade",
        transition_duration: float = 0.5,
        clip_duration: float = 8.0,
    ):
        self._config = TransitionConfig(
            type=transition_type,
            duration=transition_duration,
            clip_duration=clip_duration,
        )
        self._stitcher = VideoStitcher(self._config)

    async def stitch_clips(
        self,
        clips: list[dict[str, Any]],
        audio_tracks: Optional[dict[int, bytes]] = None,
    ) -> StitchResult:
        """Stitch video clips together with transitions and optional audio.

        Args:
            clips: List of dicts with 'video_bytes' and 'scene_number' keys.
            audio_tracks: Optional dict mapping scene_number → audio bytes.

        Returns:
            StitchResult with final video.
        """
        if not clips:
            return StitchResult(error="No clips to stitch")

        # Sort by scene number
        sorted_clips = sorted(clips, key=lambda c: c.get("scene_number", 0))
        clip_data = [c["video_bytes"] for c in sorted_clips if c.get("video_bytes")]

        logger.info("Stitching %d clips with %s transition", len(clip_data), self._config.type)

        # Stitch video clips
        result = await self._stitcher.stitch(clip_data, self._config)

        if not result.success:
            logger.error("Stitching failed: %s", result.error)
            return result

        # Mux audio if provided
        if audio_tracks and result.video_bytes:
            try:
                combined_audio = await self._combine_audio_tracks(audio_tracks)
                if combined_audio:
                    result.video_bytes = await self._stitcher.mux_audio(
                        result.video_bytes, combined_audio
                    )
                    logger.info("Audio muxed into final video")
            except Exception as e:
                logger.warning("Audio muxing failed, returning video without audio: %s", e)

        return result

    async def _combine_audio_tracks(
        self,
        audio_tracks: dict[int, bytes],
    ) -> Optional[bytes]:
        """Combine per-scene audio tracks into a single audio stream."""
        if not audio_tracks:
            return None

        # Simple approach: concatenate audio files in scene order
        sorted_tracks = sorted(audio_tracks.items(), key=lambda x: x[0])

        # For now, return the concatenated raw bytes
        # In production, use FFmpeg to properly concatenate audio
        combined = b""
        for _, audio_bytes in sorted_tracks:
            combined += audio_bytes

        return combined if combined else None
