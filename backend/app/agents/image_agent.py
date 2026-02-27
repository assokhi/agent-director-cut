"""
Image Agent — Imagen 3 illustration generation.

Generates per-scene illustrations with theme/palette consistency.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.schemas.story import BackgroundContext, Scene, StoryScript

logger = logging.getLogger(__name__)


class ImageAgent:
    """Generates illustrations for each scene using Imagen 3."""

    def __init__(self, provider_router: Optional[Any] = None):
        self._router = provider_router
        self._style_ref: Optional[bytes] = None  # First image as style reference

    async def generate_illustration(
        self,
        scene: Scene,
        background: BackgroundContext,
        style_reference: Optional[bytes] = None,
    ) -> bytes:
        """Generate a single illustration for a scene."""
        prompt = self._build_prompt(scene, background)

        if self._router:
            try:
                image_bytes = await self._router.generate_image(
                    prompt=prompt,
                    aspect_ratio=scene.voice_config.language,  # unused, just placeholder
                    scene_number=scene.number,
                )

                # Store first image as style reference
                if scene.number == 1 and self._style_ref is None:
                    self._style_ref = image_bytes

                logger.info("Generated image for scene %d (%d bytes)", scene.number, len(image_bytes))
                return image_bytes

            except Exception as e:
                logger.error("Image generation failed for scene %d: %s", scene.number, e)
                raise
        else:
            # Return placeholder for testing
            return self._generate_placeholder(scene.number)

    async def generate_all(
        self,
        script: StoryScript,
    ) -> dict[int, bytes]:
        """Generate illustrations for all scenes."""
        results: dict[int, bytes] = {}
        for scene in script.scenes:
            try:
                image = await self.generate_illustration(
                    scene, script.background_context
                )
                results[scene.number] = image
            except Exception as e:
                logger.error("Failed to generate image for scene %d: %s", scene.number, e)
        return results

    def _build_prompt(self, scene: Scene, background: BackgroundContext) -> str:
        """Build an enhanced image generation prompt."""
        parts = [
            scene.image_prompt or scene.visual_description,
        ]
        if background.visual_style:
            parts.append(f"Art style: {background.visual_style}")
        if background.color_palette:
            parts.append(f"Color palette: {', '.join(background.color_palette)}")
        if background.tone:
            parts.append(f"Mood/tone: {background.tone}")
        if background.theme:
            parts.append(f"Theme: {background.theme}")

        parts.append("High quality, detailed, professional illustration.")
        return ". ".join(parts)

    def _generate_placeholder(self, scene_number: int) -> bytes:
        """Generate a simple placeholder image for testing."""
        try:
            from PIL import Image, ImageDraw, ImageFont
            import io

            img = Image.new("RGB", (1920, 1080), color=(30, 30, 50))
            draw = ImageDraw.Draw(img)
            text = f"Scene {scene_number}"
            draw.text((860, 500), text, fill=(200, 200, 255))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
        except ImportError:
            return b"placeholder_image"
