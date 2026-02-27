"""
Director Agent — Cinematic Script Generation.

Generates structured StoryScript with per-scene visual/audio prompts.
Supports revision for HITL feedback loop.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.schemas.feedback import FeedbackAction
from app.schemas.story import (
    BackgroundContext,
    FullContext,
    Scene,
    StoryScript,
    TransitionType,
    VoiceConfig,
)

logger = logging.getLogger(__name__)

# --- System Prompt ---

DIRECTOR_SYSTEM_PROMPT = """You are a cinematic story director for an AI storytelling system.
You create structured scripts that will be turned into multimedia videos with images, narration, and video clips.

Rules:
1. Create a compelling narrative divided into scenes (each scene = one 8-second video clip)
2. Each scene must have:
   - narration_text: The narrator's spoken text (30-50 words, fits in 8 seconds)
   - visual_description: Detailed visual description for image generation
   - video_prompt: Enhanced prompt for video generation (cinematic, specific camera angles)
   - image_prompt: Prompt optimized for still image generation
3. Maintain visual and narrative continuity across ALL scenes
4. Include the theme, color palette, and tone in every visual description
5. Return a valid JSON StoryScript

Output format:
{
  "title": "story title",
  "theme": "theme",
  "genre": "genre",
  "total_duration": N,
  "scenes": [
    {
      "number": 1,
      "title": "scene title",
      "narration_text": "narrator speaks this...",
      "visual_description": "detailed visual for this scene...",
      "video_prompt": "cinematic video generation prompt...",
      "image_prompt": "image generation prompt...",
      "duration_seconds": 8,
      "transition": "fade"
    }
  ],
  "background_context": {
    "theme": "...",
    "color_palette": ["color1", "color2", "color3"],
    "tone": "...",
    "visual_style": "...",
    "story_summary_so_far": ""
  }
}
"""

REVISION_PROMPT_TEMPLATE = """The user wants to modify the story script.

Original script:
{original_script}

User feedback:
- Action: {action}
- Details: {details}
- Target scene: {target_scene}

Revision instructions:
- If target_scene is specified, ONLY modify that scene. Keep all other scenes EXACTLY the same.
- If no target_scene, apply the feedback to the entire story.
- Maintain narrative continuity even with changes.
- Return the full updated script in the same JSON format.
"""


class DirectorAgent:
    """Generates and revises structured story scripts."""

    def __init__(self, provider_router: Optional[Any] = None):
        self._router = provider_router

    async def generate_script(self, context: FullContext) -> StoryScript:
        """Generate a complete story script from the full context."""
        if self._router:
            return await self._generate_with_llm(context)
        return self._generate_fallback(context)

    async def _generate_with_llm(self, context: FullContext) -> StoryScript:
        """Use LLM for intelligent script generation."""
        try:
            prompt = self._build_generation_prompt(context)
            response = await self._router.generate_text(
                prompt=prompt,
                purpose="script",
                system_instruction=DIRECTOR_SYSTEM_PROMPT,
                temperature=0.8,
                max_tokens=8192,
            )
            return self._parse_script(response, context)
        except Exception as e:
            logger.error("LLM script generation failed: %s, using fallback", e)
            return self._generate_fallback(context)

    def _build_generation_prompt(self, context: FullContext) -> str:
        """Build the prompt for script generation."""
        return f"""Create a story script for:
Prompt: {context.original_prompt}
Theme: {context.theme}
Visual Style: {context.visual_style}
Colors: {', '.join(context.color_palette) if context.color_palette else 'Auto-choose'}
Tone: {context.tone}
Voice: {context.voice}
Target Duration: {context.target_duration} seconds (~{context.num_scenes} scenes of 8 seconds each)
Aspect Ratio: {context.aspect_ratio}
Additional: {context.additional_instructions}

Generate exactly {context.num_scenes} scenes.
"""

    def _parse_script(self, response: str, context: FullContext) -> StoryScript:
        """Parse LLM response into StoryScript."""
        try:
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]

            data = json.loads(json_str.strip())

            scenes = []
            for s in data.get("scenes", []):
                scenes.append(Scene(
                    number=s.get("number", len(scenes) + 1),
                    title=s.get("title", f"Scene {len(scenes) + 1}"),
                    narration_text=s.get("narration_text", ""),
                    visual_description=s.get("visual_description", ""),
                    video_prompt=s.get("video_prompt", s.get("visual_description", "")),
                    image_prompt=s.get("image_prompt", s.get("visual_description", "")),
                    duration_seconds=s.get("duration_seconds", 8),
                    transition=TransitionType(s.get("transition", "fade")),
                    voice_config=VoiceConfig(voice_name=context.voice),
                ))

            bg = data.get("background_context", {})
            background = BackgroundContext(
                theme=bg.get("theme", context.theme),
                color_palette=bg.get("color_palette", context.color_palette),
                tone=bg.get("tone", context.tone),
                visual_style=bg.get("visual_style", context.visual_style),
            )

            script = StoryScript(
                title=data.get("title", "Untitled Story"),
                theme=data.get("theme", context.theme),
                genre=data.get("genre", ""),
                scenes=scenes,
                background_context=background,
                aspect_ratio=context.aspect_ratio,
            )
            script.compute_duration()
            return script

        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("Failed to parse LLM script response: %s", e)
            return self._generate_fallback(context)

    async def revise_script(
        self,
        script: StoryScript,
        feedback: FeedbackAction,
    ) -> StoryScript:
        """Revise a script based on user feedback."""
        if self._router:
            try:
                prompt = REVISION_PROMPT_TEMPLATE.format(
                    original_script=script.model_dump_json(indent=2),
                    action=feedback.action.value,
                    details=feedback.details or feedback.reason or "",
                    target_scene=feedback.target_scene or "all",
                )
                response = await self._router.generate_text(
                    prompt=prompt,
                    purpose="script",
                    system_instruction=DIRECTOR_SYSTEM_PROMPT,
                    temperature=0.7,
                )
                context = FullContext(
                    original_prompt="",
                    theme=script.theme,
                    visual_style=script.background_context.visual_style,
                    tone=script.background_context.tone,
                    color_palette=script.background_context.color_palette,
                )
                return self._parse_script(response, context)
            except Exception as e:
                logger.error("Script revision failed: %s", e)

        # Fallback: return script with minor edits if targeting specific scene
        if feedback.target_scene and 1 <= feedback.target_scene <= len(script.scenes):
            idx = feedback.target_scene - 1
            scene = script.scenes[idx]
            modification = feedback.details or feedback.reason or ""
            scene.narration_text += f" [{modification}]"
            scene.visual_description += f" {modification}"
        return script

    def _generate_fallback(self, context: FullContext) -> StoryScript:
        """Generate a basic script without LLM (for testing/offline dev)."""
        num_scenes = max(1, context.num_scenes)
        scenes = []
        for i in range(num_scenes):
            scenes.append(Scene(
                number=i + 1,
                title=f"Scene {i + 1}",
                narration_text=f"Scene {i + 1} of the {context.theme or 'story'}. {context.original_prompt}",
                visual_description=f"{context.visual_style or 'Cinematic'} scene depicting {context.original_prompt}. "
                                   f"Theme: {context.theme}. Tone: {context.tone}.",
                video_prompt=f"Cinematic {context.visual_style or 'realistic'} video of "
                             f"{context.original_prompt}, scene {i + 1}, {context.tone} mood",
                image_prompt=f"{context.visual_style or 'Cinematic'} illustration of "
                             f"{context.original_prompt}, {context.theme} theme",
                duration_seconds=8,
                transition=TransitionType.FADE,
                voice_config=VoiceConfig(voice_name=context.voice),
            ))

        script = StoryScript(
            title=f"{context.theme or 'Story'}: {context.original_prompt[:50]}",
            theme=context.theme,
            scenes=scenes,
            background_context=BackgroundContext(
                theme=context.theme,
                color_palette=context.color_palette,
                tone=context.tone,
                visual_style=context.visual_style,
            ),
            aspect_ratio=context.aspect_ratio,
        )
        script.compute_duration()
        return script
