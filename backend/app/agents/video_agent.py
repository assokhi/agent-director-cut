"""
Video Agent — Veo 3.1 clip generation with last-frame continuation.

Generates sequential video clips with visual continuity using
the last frame of each clip as input for the next.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import tempfile
from typing import Any, Optional

from app.schemas.story import BackgroundContext, Scene, StoryScript

logger = logging.getLogger(__name__)


class VideoAgent:
    """Generates video clips per scene with Veo 3.1 and last-frame continuity."""

    def __init__(self, provider_router: Optional[Any] = None, clip_duration: int = 8):
        self._router = provider_router
        self._clip_duration = clip_duration

    async def generate_clip(
        self,
        scene: Scene,
        background: BackgroundContext,
        previous_last_frame: Optional[bytes] = None,
        story_summary: str = "",
    ) -> dict[str, Any]:
        """Generate an 8-sec video clip, using last frame for continuity.

        Returns:
            dict with keys: video_bytes, last_frame, scene_number, duration
        """
        enhanced_prompt = self._build_enhanced_prompt(
            scene, background, story_summary
        )

        if self._router:
            try:
                video_bytes = await self._router.generate_video(
                    prompt=enhanced_prompt,
                    image=previous_last_frame,  # Image-to-video for continuation
                    duration_seconds=self._clip_duration,
                    aspect_ratio=scene.voice_config.language,  # placeholder
                    scene_number=scene.number,
                )

                # Extract last frame for next clip
                last_frame = await self.extract_last_frame(video_bytes)

                logger.info(
                    "Generated video clip for scene %d (%d bytes, last_frame=%s)",
                    scene.number, len(video_bytes), last_frame is not None,
                )

                return {
                    "video_bytes": video_bytes,
                    "last_frame": last_frame,
                    "scene_number": scene.number,
                    "duration": self._clip_duration,
                }

            except Exception as e:
                logger.error("Video generation failed for scene %d: %s", scene.number, e)
                raise
        else:
            # Placeholder for testing
            return {
                "video_bytes": b"placeholder_video",
                "last_frame": None,
                "scene_number": scene.number,
                "duration": self._clip_duration,
            }

    async def generate_all_sequential(
        self,
        script: StoryScript,
    ) -> list[dict[str, Any]]:
        """Generate all clips sequentially, passing last_frame forward."""
        clips: list[dict[str, Any]] = []
        last_frame: Optional[bytes] = None
        story_summary = ""

        for scene in script.scenes:
            # Build cumulative story summary
            story_summary += f" Scene {scene.number}: {scene.narration_text}"

            clip = await self.generate_clip(
                scene=scene,
                background=script.background_context,
                previous_last_frame=last_frame,
                story_summary=story_summary.strip(),
            )

            clips.append(clip)
            last_frame = clip.get("last_frame")

        return clips

    def _build_enhanced_prompt(
        self,
        scene: Scene,
        background: BackgroundContext,
        story_summary: str = "",
    ) -> str:
        """Build an enhanced video generation prompt with context."""
        parts = [
            f"Scene {scene.number}: {scene.video_prompt or scene.visual_description}",
        ]

        if story_summary:
            parts.append(f"Story context so far: {story_summary}")
        parts.append("Visual continuity: Continue from the previous scene seamlessly.")

        if background.theme:
            parts.append(f"Theme: {background.theme}")
        if background.color_palette:
            parts.append(f"Color palette: {', '.join(background.color_palette)}")
        if background.tone:
            parts.append(f"Tone: {background.tone}")
        if background.visual_style:
            parts.append(f"Visual style: {background.visual_style}")

        parts.append("Cinematic quality, smooth camera movement, professional cinematography.")

        return "\n".join(parts)

    async def extract_last_frame(self, video_bytes: bytes) -> Optional[bytes]:
        """Extract the last frame from a video clip using FFmpeg."""
        try:
            return await asyncio.to_thread(self._extract_last_frame_sync, video_bytes)
        except Exception as e:
            logger.warning("Failed to extract last frame: %s", e)
            return None

    @staticmethod
    def _extract_last_frame_sync(video_bytes: bytes) -> Optional[bytes]:
        """Synchronous last-frame extraction with FFmpeg."""
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=True) as video_file:
            video_file.write(video_bytes)
            video_file.flush()

            with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as frame_file:
                cmd = [
                    "ffmpeg", "-y",
                    "-sseof", "-0.1",      # Seek to 0.1s before end
                    "-i", video_file.name,
                    "-vframes", "1",        # Extract 1 frame
                    "-q:v", "2",            # High quality
                    frame_file.name,
                ]

                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=30,
                )

                if result.returncode == 0:
                    frame_file.seek(0)
                    return frame_file.read()

                logger.warning("FFmpeg last-frame extraction failed: %s", result.stderr.decode())
                return None
