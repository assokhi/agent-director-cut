"""
Video Stitcher Service — FFmpeg operations.

Handles crossfade transitions, audio muxing, and video concatenation.
"""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TransitionConfig:
    """Configuration for video transitions."""
    type: str = "fade"            # fade | wipeleft | slideright | dissolve
    duration: float = 0.5         # Transition duration in seconds
    clip_duration: float = 8.0    # Duration of each clip


@dataclass
class StitchResult:
    """Result of a video stitching operation."""
    video_bytes: bytes = b""
    output_path: str = ""
    total_duration: float = 0.0
    num_clips: int = 0
    success: bool = False
    error: Optional[str] = None


class VideoStitcher:
    """FFmpeg-based video stitching with crossfade transitions."""

    def __init__(self, config: Optional[TransitionConfig] = None):
        self._config = config or TransitionConfig()
        self._verify_ffmpeg()

    def _verify_ffmpeg(self) -> None:
        """Check that FFmpeg is available."""
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                timeout=5,
            )
            if result.returncode != 0:
                logger.warning("FFmpeg not found or not working properly")
        except FileNotFoundError:
            logger.warning("FFmpeg binary not found — stitching will not work")
        except Exception as e:
            logger.warning("FFmpeg check failed: %s", e)

    async def stitch(
        self,
        clip_data: list[bytes],
        transition: Optional[TransitionConfig] = None,
    ) -> StitchResult:
        """Stitch multiple video clips with crossfade transitions."""
        if not clip_data:
            return StitchResult(error="No clips to stitch")

        if len(clip_data) == 1:
            return StitchResult(
                video_bytes=clip_data[0],
                total_duration=self._config.clip_duration,
                num_clips=1,
                success=True,
            )

        config = transition or self._config

        try:
            return await asyncio.to_thread(
                self._stitch_sync, clip_data, config
            )
        except Exception as e:
            logger.error("Stitching failed: %s", e)
            # Fallback: simple concatenation without transitions
            try:
                return await asyncio.to_thread(
                    self._simple_concat, clip_data
                )
            except Exception as e2:
                return StitchResult(error=f"Both stitch and concat failed: {e}, {e2}")

    def _stitch_sync(
        self,
        clips: list[bytes],
        config: TransitionConfig,
    ) -> StitchResult:
        """Synchronous FFmpeg crossfade stitching."""
        tmpdir = tempfile.mkdtemp(prefix="stitch_")
        try:
            # Write all clips to temp files
            clip_paths: list[str] = []
            for i, clip_bytes in enumerate(clips):
                path = os.path.join(tmpdir, f"clip_{i:03d}.mp4")
                with open(path, "wb") as f:
                    f.write(clip_bytes)
                clip_paths.append(path)

            output_path = os.path.join(tmpdir, "output.mp4")

            # Build FFmpeg filter_complex for chained xfades
            if len(clip_paths) == 2:
                self._xfade_two(clip_paths, output_path, config)
            else:
                self._xfade_chain(clip_paths, output_path, config)

            # Read result
            with open(output_path, "rb") as f:
                video_bytes = f.read()

            num_clips = len(clips)
            total_duration = (
                config.clip_duration * num_clips
                - config.duration * (num_clips - 1)
            )

            return StitchResult(
                video_bytes=video_bytes,
                output_path=output_path,
                total_duration=total_duration,
                num_clips=num_clips,
                success=True,
            )
        except Exception as e:
            return StitchResult(error=str(e))
        finally:
            # Cleanup temp files (keep output for potential re-read)
            for path in clip_paths:
                try:
                    os.remove(path)
                except OSError:
                    pass

    def _xfade_two(
        self,
        clip_paths: list[str],
        output_path: str,
        config: TransitionConfig,
    ) -> None:
        """Crossfade two clips."""
        offset = config.clip_duration - config.duration

        cmd = [
            "ffmpeg", "-y",
            "-i", clip_paths[0],
            "-i", clip_paths[1],
            "-filter_complex",
            f"xfade=transition={config.type}:duration={config.duration}:offset={offset}",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            output_path,
        ]
        self._run_ffmpeg(cmd)

    def _xfade_chain(
        self,
        clip_paths: list[str],
        output_path: str,
        config: TransitionConfig,
    ) -> None:
        """Chain multiple crossfades for 3+ clips."""
        n = len(clip_paths)

        inputs = []
        for path in clip_paths:
            inputs.extend(["-i", path])

        # Build filter_complex for chained xfades
        filter_parts: list[str] = []
        prev_label = "[0:v]"
        current_offset = config.clip_duration - config.duration

        for i in range(1, n):
            next_label = f"[v{i}]" if i < n - 1 else "[vout]"
            filter_parts.append(
                f"{prev_label}[{i}:v]xfade=transition={config.type}"
                f":duration={config.duration}:offset={current_offset}{next_label}"
            )
            prev_label = next_label
            current_offset += config.clip_duration - config.duration

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            output_path,
        ]
        self._run_ffmpeg(cmd)

    def _simple_concat(self, clips: list[bytes]) -> StitchResult:
        """Simple concatenation without transitions (fallback)."""
        tmpdir = tempfile.mkdtemp(prefix="concat_")
        try:
            clip_paths: list[str] = []
            for i, clip_bytes in enumerate(clips):
                path = os.path.join(tmpdir, f"clip_{i:03d}.mp4")
                with open(path, "wb") as f:
                    f.write(clip_bytes)
                clip_paths.append(path)

            # Write concat file
            list_path = os.path.join(tmpdir, "list.txt")
            with open(list_path, "w") as f:
                for path in clip_paths:
                    f.write(f"file '{path}'\n")

            output_path = os.path.join(tmpdir, "output.mp4")

            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", list_path,
                "-c", "copy",
                output_path,
            ]
            self._run_ffmpeg(cmd)

            with open(output_path, "rb") as f:
                video_bytes = f.read()

            return StitchResult(
                video_bytes=video_bytes,
                total_duration=self._config.clip_duration * len(clips),
                num_clips=len(clips),
                success=True,
            )
        except Exception as e:
            return StitchResult(error=f"Simple concat failed: {e}")

    async def mux_audio(
        self,
        video_bytes: bytes,
        audio_bytes: bytes,
    ) -> bytes:
        """Mux narration audio track onto the final video."""
        return await asyncio.to_thread(self._mux_audio_sync, video_bytes, audio_bytes)

    def _mux_audio_sync(self, video_bytes: bytes, audio_bytes: bytes) -> bytes:
        """Synchronous audio muxing."""
        tmpdir = tempfile.mkdtemp(prefix="mux_")
        video_path = os.path.join(tmpdir, "video.mp4")
        audio_path = os.path.join(tmpdir, "audio.wav")
        output_path = os.path.join(tmpdir, "output.mp4")

        with open(video_path, "wb") as f:
            f.write(video_bytes)
        with open(audio_path, "wb") as f:
            f.write(audio_bytes)

        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            output_path,
        ]
        self._run_ffmpeg(cmd)

        with open(output_path, "rb") as f:
            return f.read()

    @staticmethod
    def _run_ffmpeg(cmd: list[str], timeout: int = 300) -> None:
        """Run an FFmpeg command with error handling."""
        result = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode(errors="replace")
            logger.error("FFmpeg command failed: %s", stderr[:500])
            raise RuntimeError(f"FFmpeg error (code {result.returncode}): {stderr[:200]}")
