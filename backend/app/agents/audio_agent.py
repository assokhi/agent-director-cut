"""
Audio Agent — Gemini TTS narration generation.

Generates per-scene narration audio with voice configuration.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.schemas.story import Scene, StoryScript, VoiceConfig

logger = logging.getLogger(__name__)


class AudioAgent:
    """Generates narration audio for each scene using Gemini TTS."""

    def __init__(self, provider_router: Optional[Any] = None):
        self._router = provider_router

    async def generate_narration(
        self,
        scene: Scene,
        voice_config: Optional[VoiceConfig] = None,
    ) -> bytes:
        """Generate narration audio for a single scene."""
        config = voice_config or scene.voice_config
        text = scene.narration_text

        if not text:
            logger.warning("No narration text for scene %d, returning silence", scene.number)
            return self._generate_silence()

        if self._router:
            try:
                audio_bytes = await self._router.generate_speech(
                    text=text,
                    voice=config.voice_name,
                    language=config.language,
                    speaking_rate=config.speaking_rate,
                )
                logger.info(
                    "Generated narration for scene %d (%d bytes, voice=%s)",
                    scene.number, len(audio_bytes), config.voice_name,
                )
                return audio_bytes
            except Exception as e:
                logger.error("TTS failed for scene %d: %s", scene.number, e)
                raise
        else:
            return self._generate_silence()

    async def generate_all(
        self,
        script: StoryScript,
        voice_override: Optional[VoiceConfig] = None,
    ) -> dict[int, bytes]:
        """Generate narration for all scenes."""
        results: dict[int, bytes] = {}
        for scene in script.scenes:
            try:
                audio = await self.generate_narration(scene, voice_override)
                results[scene.number] = audio
            except Exception as e:
                logger.error("Failed to generate audio for scene %d: %s", scene.number, e)
                results[scene.number] = self._generate_silence()
        return results

    def _generate_silence(self, duration_ms: int = 8000) -> bytes:
        """Generate a silent WAV file for fallback."""
        import struct

        sample_rate = 16000
        num_channels = 1
        bits_per_sample = 16
        num_samples = int(sample_rate * duration_ms / 1000)
        data_size = num_samples * num_channels * (bits_per_sample // 8)

        # WAV header
        header = struct.pack(
            "<4sI4s4sIHHIIHH4sI",
            b"RIFF",
            36 + data_size,
            b"WAVE",
            b"fmt ",
            16,  # chunk size
            1,  # PCM format
            num_channels,
            sample_rate,
            sample_rate * num_channels * (bits_per_sample // 8),
            num_channels * (bits_per_sample // 8),
            bits_per_sample,
            b"data",
            data_size,
        )

        # Silent audio data
        silence = b"\x00" * data_size

        return header + silence
