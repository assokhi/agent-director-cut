"""
Unit tests — Director Agent.
"""

import pytest
from app.agents.director_agent import DirectorAgent
from app.schemas.feedback import ActionType, FeedbackAction
from app.schemas.story import FullContext, StoryScript


class TestDirectorAgent:
    """Test director agent fallback script generation and revision."""

    def setup_method(self):
        self.agent = DirectorAgent(provider_router=None)  # Fallback mode

    @pytest.mark.asyncio
    async def test_generate_script_fallback(self):
        """Fallback script generation should create valid StoryScript."""
        context = FullContext(
            original_prompt="A robot learns to feel emotions",
            theme="Sci-Fi",
            visual_style="cinematic_realistic",
            tone="dramatic",
            num_scenes=3,
            target_duration=24,
        )

        script = await self.agent.generate_script(context)

        assert isinstance(script, StoryScript)
        assert len(script.scenes) == 3
        assert script.theme == "Sci-Fi"
        assert script.total_duration == 24
        assert script.title

    @pytest.mark.asyncio
    async def test_scene_numbering(self):
        """Each scene should have the correct sequential number."""
        context = FullContext(
            original_prompt="Test story",
            num_scenes=4,
        )

        script = await self.agent.generate_script(context)

        for i, scene in enumerate(script.scenes):
            assert scene.number == i + 1

    @pytest.mark.asyncio
    async def test_each_scene_has_prompts(self):
        """Each scene should have narration, visual, video, and image prompts."""
        context = FullContext(
            original_prompt="A forest adventure",
            theme="Fantasy",
            visual_style="watercolor",
            tone="mysterious",
            num_scenes=2,
        )

        script = await self.agent.generate_script(context)

        for scene in script.scenes:
            assert scene.narration_text, f"Scene {scene.number} missing narration"
            assert scene.visual_description, f"Scene {scene.number} missing visual"
            assert scene.video_prompt, f"Scene {scene.number} missing video prompt"
            assert scene.image_prompt, f"Scene {scene.number} missing image prompt"

    @pytest.mark.asyncio
    async def test_revise_script_targeted_scene(self):
        """Targeted modification should only change the specified scene."""
        context = FullContext(
            original_prompt="A city at night",
            num_scenes=3,
        )
        original_script = await self.agent.generate_script(context)

        # Store original narrations
        original_narrations = [s.narration_text for s in original_script.scenes]

        feedback = FeedbackAction(
            action=ActionType.MODIFY,
            target_scene=2,
            details="Make it more mysterious",
        )

        revised = await self.agent.revise_script(original_script, feedback)

        # Scene 1 and 3 should be unchanged
        assert revised.scenes[0].narration_text == original_narrations[0]
        assert revised.scenes[2].narration_text == original_narrations[2]
        # Scene 2 should be modified
        assert revised.scenes[1].narration_text != original_narrations[1]

    @pytest.mark.asyncio
    async def test_single_scene_script(self):
        """Should handle generating a single-scene script."""
        context = FullContext(
            original_prompt="A single moment",
            num_scenes=1,
        )

        script = await self.agent.generate_script(context)

        assert len(script.scenes) == 1
        assert script.scenes[0].number == 1
