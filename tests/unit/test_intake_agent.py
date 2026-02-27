"""
Unit tests — Intake Agent.
"""

import pytest
from app.agents.intake_agent import IntakeAgent


class TestIntakeAgent:
    """Test intake agent heuristic analysis and answer merging."""

    def setup_method(self):
        self.agent = IntakeAgent(provider_router=None)

    @pytest.mark.asyncio
    async def test_analyze_detailed_prompt_no_questions(self):
        """A detailed prompt should result in few or no questions."""
        prompt = "Create a dark cyberpunk story with neon visuals in realistic style"
        result = await self.agent.analyze_prompt(prompt)

        # Should detect theme and tone, reducing questions
        assert result.extracted_context.get("theme") == "Cyberpunk"
        assert result.extracted_context.get("tone") == "Dark"
        # Visual style question may still appear since "realistic" is not exact match
        assert len(result.questions) <= 3

    @pytest.mark.asyncio
    async def test_analyze_vague_prompt_generates_questions(self):
        """A vague prompt should generate clarifying questions."""
        prompt = "Tell me a story about a cat"
        result = await self.agent.analyze_prompt(prompt)

        assert len(result.questions) >= 2
        question_ids = [q.id for q in result.questions]
        assert "theme" in question_ids
        assert "tone" in question_ids

    @pytest.mark.asyncio
    async def test_question_options_include_auto_and_custom(self):
        """Each question should have auto-choose and custom options."""
        prompt = "A story"
        result = await self.agent.analyze_prompt(prompt)

        for question in result.questions:
            option_values = [o.value for o in question.options]
            assert "auto" in option_values, f"Question {question.id} missing auto option"
            assert "custom" in option_values, f"Question {question.id} missing custom option"

    def test_merge_answers_basic(self):
        """Merging answers should produce a valid FullContext."""
        from app.schemas.story import QuestionSet

        question_set = QuestionSet(
            questions=[],
            extracted_context={"theme": "Cyberpunk"},
        )
        answers = {"tone": "dark", "visual_style": "cinematic_realistic"}

        context = self.agent.merge_answers(question_set, answers, "My cyberpunk story")

        assert context.original_prompt == "My cyberpunk story"
        assert context.theme == "Cyberpunk"
        assert context.tone == "dark"
        assert context.visual_style == "cinematic_realistic"

    def test_merge_answers_auto_choose_defaults(self):
        """Auto answers should be replaced with smart defaults."""
        from app.schemas.story import QuestionSet

        question_set = QuestionSet(
            questions=[],
            extracted_context={},
        )
        answers = {"theme": "auto", "tone": "auto"}

        context = self.agent.merge_answers(question_set, answers, "A story")

        assert context.theme == "adventure"  # Default from _auto_choose
        assert context.tone == "dramatic"

    def test_max_questions_capped(self):
        """Heuristic should not generate more than 5 questions."""
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(
            self.agent.analyze_prompt("once upon a time")
        )
        assert len(result.questions) <= 5
