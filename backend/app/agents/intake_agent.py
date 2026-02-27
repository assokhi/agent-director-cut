"""
Intake Agent — Smart Question Flow.

Analyzes user prompts to identify missing information and generates
targeted questions with pre-built options.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.schemas.story import FullContext, IntakeOption, IntakeQuestion, QuestionSet

logger = logging.getLogger(__name__)

# --- System Prompt ---

INTAKE_SYSTEM_PROMPT = """You are a creative intake specialist for a multimodal AI storytelling system.
Your job is to analyze the user's prompt and determine what information is needed for high-quality
story + video generation.

Rules:
1. First, extract ALL information already provided in the prompt (theme, style, tone, colors, etc.)
2. Only ask for CRITICAL missing parameters — max 5 questions
3. For each question, provide 3-4 specific options + "Custom" + "Auto-choose"
4. Categories to check: theme/genre, visual style, color palette, voice/tone,
   story arc, transitions, target duration, aspect ratio
5. NEVER re-ask what's already been provided
6. If the prompt is detailed enough (has theme + style + tone), skip questions entirely
7. Output MUST be valid JSON

Output format:
{
  "extracted": {
    "theme": "...",
    "visual_style": "...",
    "tone": "...",
    "colors": [...],
    "voice": "...",
    "duration": ...,
    "aspect_ratio": "...",
    "additional_details": "..."
  },
  "questions": [
    {
      "id": "category_name",
      "text": "Question text?",
      "options": [
        {"label": "Option 1", "value": "option1"},
        {"label": "Option 2", "value": "option2"},
        {"label": "Option 3", "value": "option3"},
        {"label": "Custom", "value": "custom", "is_custom": true},
        {"label": "Auto-choose", "value": "auto", "is_auto": true}
      ],
      "required": true,
      "category": "theme"
    }
  ]
}

If no questions are needed (prompt is detailed enough), return:
{"extracted": {...}, "questions": []}
"""


class IntakeAgent:
    """Analyzes user prompts and generates smart clarifying questions."""

    def __init__(self, provider_router: Optional[Any] = None):
        self._router = provider_router

    async def analyze_prompt(self, prompt: str) -> QuestionSet:
        """Analyze user prompt → extract info + generate questions for missing params."""
        if self._router:
            return await self._analyze_with_llm(prompt)
        return self._analyze_heuristic(prompt)

    async def _analyze_with_llm(self, prompt: str) -> QuestionSet:
        """Use LLM to intelligently analyze the prompt."""
        try:
            response = await self._router.generate_text(
                prompt=f"Analyze this user prompt for story generation:\n\n{prompt}",
                purpose="script",
                system_instruction=INTAKE_SYSTEM_PROMPT,
                temperature=0.3,
            )

            # Parse JSON response
            parsed = self._parse_response(response)
            return parsed
        except Exception as e:
            logger.error("LLM intake analysis failed: %s, falling back to heuristic", e)
            return self._analyze_heuristic(prompt)

    def _parse_response(self, response: str) -> QuestionSet:
        """Parse LLM JSON response into QuestionSet."""
        try:
            # Extract JSON from response (handle markdown code blocks)
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]

            data = json.loads(json_str.strip())

            extracted = data.get("extracted", {})
            questions = []
            for q in data.get("questions", []):
                options = [
                    IntakeOption(
                        label=o.get("label", ""),
                        value=o.get("value", ""),
                        description=o.get("description", ""),
                        is_custom=o.get("is_custom", False),
                        is_auto=o.get("is_auto", False),
                    )
                    for o in q.get("options", [])
                ]
                questions.append(
                    IntakeQuestion(
                        id=q.get("id", ""),
                        text=q.get("text", ""),
                        options=options,
                        required=q.get("required", True),
                        category=q.get("category", ""),
                    )
                )

            return QuestionSet(questions=questions, extracted_context=extracted)
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("Failed to parse LLM response as JSON: %s", e)
            return QuestionSet()

    def _analyze_heuristic(self, prompt: str) -> QuestionSet:
        """Fallback heuristic analysis when LLM is unavailable."""
        prompt_lower = prompt.lower()
        extracted: dict[str, str] = {}
        questions: list[IntakeQuestion] = []

        # Extract what we can from the prompt
        themes = {
            "cyberpunk": "Cyberpunk", "fantasy": "Fantasy", "noir": "Noir",
            "sci-fi": "Sci-Fi", "horror": "Horror", "comedy": "Comedy",
            "romance": "Romance", "adventure": "Adventure", "mystery": "Mystery",
        }
        for keyword, theme in themes.items():
            if keyword in prompt_lower:
                extracted["theme"] = theme
                break

        tones = {
            "dark": "Dark", "bright": "Bright", "mysterious": "Mysterious",
            "cheerful": "Cheerful", "dramatic": "Dramatic", "calm": "Calm",
        }
        for keyword, tone in tones.items():
            if keyword in prompt_lower:
                extracted["tone"] = tone
                break

        # Generate questions for missing info
        if "theme" not in extracted:
            questions.append(IntakeQuestion(
                id="theme",
                text="What genre/theme would you like for your story?",
                options=[
                    IntakeOption(label="Cyberpunk", value="cyberpunk"),
                    IntakeOption(label="Fantasy", value="fantasy"),
                    IntakeOption(label="Noir / Mystery", value="noir"),
                    IntakeOption(label="Sci-Fi", value="scifi"),
                    IntakeOption(label="Custom", value="custom", is_custom=True),
                    IntakeOption(label="Auto-choose", value="auto", is_auto=True),
                ],
                category="theme",
            ))

        if "tone" not in extracted:
            questions.append(IntakeQuestion(
                id="tone",
                text="What tone/mood should the story have?",
                options=[
                    IntakeOption(label="Dark & Mysterious", value="dark"),
                    IntakeOption(label="Bright & Cheerful", value="bright"),
                    IntakeOption(label="Dramatic & Epic", value="dramatic"),
                    IntakeOption(label="Custom", value="custom", is_custom=True),
                    IntakeOption(label="Auto-choose", value="auto", is_auto=True),
                ],
                category="tone",
            ))

        if not any(w in prompt_lower for w in ["style", "visual", "realistic", "animated", "cartoon"]):
            questions.append(IntakeQuestion(
                id="visual_style",
                text="What visual style do you prefer?",
                options=[
                    IntakeOption(label="Cinematic Realistic", value="cinematic_realistic"),
                    IntakeOption(label="Animated / 3D", value="animated_3d"),
                    IntakeOption(label="Watercolor / Painterly", value="watercolor"),
                    IntakeOption(label="Custom", value="custom", is_custom=True),
                    IntakeOption(label="Auto-choose", value="auto", is_auto=True),
                ],
                category="visual_style",
            ))

        # Limit to max 5 questions
        questions = questions[:5]

        return QuestionSet(questions=questions, extracted_context=extracted)

    def merge_answers(
        self,
        question_set: QuestionSet,
        answers: dict[str, str],
        original_prompt: str,
    ) -> FullContext:
        """Merge extracted context + user answers into complete FullContext."""
        merged = {**question_set.extracted_context, **answers}

        # Handle "auto" answers — use smart defaults
        for key, value in merged.items():
            if value == "auto":
                merged[key] = self._auto_choose(key, original_prompt)

        return FullContext(
            original_prompt=original_prompt,
            theme=merged.get("theme", ""),
            visual_style=merged.get("visual_style", "cinematic_realistic"),
            color_palette=merged.get("colors", "").split(",") if isinstance(merged.get("colors"), str) else merged.get("color_palette", []),
            tone=merged.get("tone", ""),
            voice=merged.get("voice", "Kore"),
            target_duration=int(merged.get("duration", 30)),
            aspect_ratio=merged.get("aspect_ratio", "16:9"),
            num_scenes=max(1, int(merged.get("duration", 30)) // 8),
            user_answers=answers,
        )

    def _auto_choose(self, category: str, prompt: str) -> str:
        """Smart auto-selection based on prompt context."""
        defaults = {
            "theme": "adventure",
            "tone": "dramatic",
            "visual_style": "cinematic_realistic",
            "voice": "Kore",
            "duration": "30",
            "aspect_ratio": "16:9",
        }
        return defaults.get(category, "")
