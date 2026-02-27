"""
Orchestrator Agent — Root ADK agent for the Creative Director pipeline.

Manages the full story generation pipeline:
  Intake → Director → Parallel(Image, Audio) → Sequential Video → Stitch → Feedback Loop
"""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator, Optional

from app.agents.intake_agent import IntakeAgent
from app.agents.director_agent import DirectorAgent
from app.config import ModelConfig
from app.core.session import SessionManager, SessionState, SessionStatus
from app.models.router import ProviderRouter
from app.schemas.feedback import ActionType, CostEstimate, FeedbackAction
from app.schemas.generation import EventType, StreamEvent
from app.schemas.story import FullContext, StoryScript
from app.services.asset_manager import AssetManager
from app.services.storage import StorageService

logger = logging.getLogger(__name__)


class OrchestratorAgent:
    """Root agent that manages the complete story generation pipeline.

    This is the main entry point for the generation flow. It coordinates:
    1. Intake (smart questions)
    2. Script generation (Director)
    3. Parallel asset generation (Image + Audio)
    4. Sequential video generation (with last-frame continuation)
    5. Video stitching (FFmpeg)
    6. HITL Feedback loop
    """

    def __init__(
        self,
        config: Optional[ModelConfig] = None,
        session_manager: Optional[SessionManager] = None,
    ):
        self._config = config or ModelConfig()
        self._session_manager = session_manager or SessionManager()

        # Initialize sub-components (lazy — agents created on demand)
        self._router: Optional[ProviderRouter] = None
        self._storage: Optional[StorageService] = None
        self._asset_manager: Optional[AssetManager] = None
        self._intake: Optional[IntakeAgent] = None
        self._director: Optional[DirectorAgent] = None

    def _ensure_initialized(self) -> None:
        """Lazy-initialize all sub-components."""
        if self._router is None:
            self._router = ProviderRouter(self._config)
        if self._storage is None:
            self._storage = StorageService(
                bucket_name=self._config.gcs_bucket,
                project_id=self._config.gcp_project_id,
            )
        if self._asset_manager is None:
            self._asset_manager = AssetManager(self._storage)
        if self._intake is None:
            self._intake = IntakeAgent(provider_router=self._router)
        if self._director is None:
            self._director = DirectorAgent(provider_router=self._router)

    async def run(
        self,
        prompt: str,
        session_id: Optional[str] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Run the full story generation pipeline, yielding stream events."""
        self._ensure_initialized()

        # Create or resume session
        session = (
            self._session_manager.get_session(session_id)
            if session_id
            else None
        ) or self._session_manager.create_session(prompt=prompt)

        session.update(status=SessionStatus.INTAKE, prompt=prompt)

        try:
            # === Phase 1: Intake ===
            yield StreamEvent(type=EventType.STATUS, data={"phase": "intake", "progress": 0.05})

            question_set = await self._intake.analyze_prompt(prompt)

            if question_set.questions:
                # Send questions to client
                yield StreamEvent(
                    type=EventType.QUESTION,
                    data={
                        "questions": [q.model_dump() for q in question_set.questions],
                        "extracted": question_set.extracted_context,
                    },
                )
                # NOTE: In real operation, the WebSocket handler pauses here
                # and waits for {type: "answers"} from the client.
                # For the pipeline, we provide a hook for answers.
                session.update(status=SessionStatus.QUESTIONING)
                return  # Pipeline pauses — resumed via handle_answers()

            # No questions needed — build context from extracted info
            full_context = self._intake.merge_answers(
                question_set, {}, prompt
            )
            session.update(
                status=SessionStatus.SCRIPTING,
                context=full_context.model_dump(),
            )

            # Continue with script generation
            async for event in self._run_from_scripting(session, full_context):
                yield event

        except Exception as e:
            logger.error("Pipeline error for session %s: %s", session.session_id, e, exc_info=True)
            session.update(status=SessionStatus.FAILED)
            yield StreamEvent(
                type=EventType.ERROR,
                data={"code": "PIPELINE_ERROR", "message": str(e)},
            )

    async def handle_answers(
        self,
        session_id: str,
        answers: dict[str, str],
    ) -> AsyncIterator[StreamEvent]:
        """Handle intake question answers and continue the pipeline."""
        self._ensure_initialized()

        session = self._session_manager.get_session(session_id)
        if not session:
            yield StreamEvent(
                type=EventType.ERROR,
                data={"code": "SESSION_NOT_FOUND", "message": f"Session {session_id} not found"},
            )
            return

        question_set = await self._intake.analyze_prompt(session.prompt)
        full_context = self._intake.merge_answers(question_set, answers, session.prompt)
        session.update(
            status=SessionStatus.SCRIPTING,
            context=full_context.model_dump(),
        )

        async for event in self._run_from_scripting(session, full_context):
            yield event

    async def _run_from_scripting(
        self,
        session: SessionState,
        context: FullContext,
    ) -> AsyncIterator[StreamEvent]:
        """Run the pipeline from script generation onwards."""
        # === Phase 2: Script Generation ===
        yield StreamEvent(type=EventType.STATUS, data={"phase": "scripting", "progress": 0.1})

        script = await self._director.generate_script(context)
        session.update(script=script, status=SessionStatus.GENERATING)

        # Stream the script to client
        yield StreamEvent(
            type=EventType.SCRIPT,
            data={
                "title": script.title,
                "theme": script.theme,
                "scene_count": script.scene_count,
                "total_duration": script.total_duration,
                "scenes": [
                    {
                        "number": s.number,
                        "title": s.title,
                        "narration_text": s.narration_text,
                    }
                    for s in script.scenes
                ],
            },
        )

        # Stream each scene's text
        for scene in script.scenes:
            yield StreamEvent(
                type=EventType.TEXT,
                scene_number=scene.number,
                data=scene.narration_text,
            )

        # === Phase 3: Cost Estimation ===
        if self._config.enable_cost_confirmation:
            estimate = CostEstimate.estimate_for_scenes(
                script.scene_count, self._config.veo_clip_duration
            )
            yield StreamEvent(
                type=EventType.COST_CONFIRMATION,
                data={
                    "estimated_cost": f"${estimate.total:.2f}",
                    "breakdown": estimate.to_breakdown(),
                    "scene_count": script.scene_count,
                },
            )
            # NOTE: Pipeline pauses here for cost confirmation
            return

        # === Phase 4+: Asset Generation ===
        async for event in self._run_asset_generation(session, script):
            yield event

    async def _run_asset_generation(
        self,
        session: SessionState,
        script: StoryScript,
    ) -> AsyncIterator[StreamEvent]:
        """Run parallel image+audio generation, then sequential video, then stitch."""
        yield StreamEvent(
            type=EventType.STATUS,
            data={"phase": "generating_assets", "progress": 0.2},
        )

        # === Phase 4: Parallel Image + Audio Generation ===
        # These will be implemented by ImageAgent and AudioAgent in Segment 5
        for scene in script.scenes:
            progress = 0.2 + (0.3 * scene.number / script.scene_count)
            yield StreamEvent(
                type=EventType.STATUS,
                scene_number=scene.number,
                data={"phase": "generating_image", "progress": progress, "scene": scene.number},
            )
            # ImageAgent.generate() will be called here

            yield StreamEvent(
                type=EventType.STATUS,
                scene_number=scene.number,
                data={"phase": "generating_audio", "progress": progress + 0.05, "scene": scene.number},
            )
            # AudioAgent.generate() will be called here

        # === Phase 5: Sequential Video Generation ===
        yield StreamEvent(
            type=EventType.STATUS,
            data={"phase": "generating_video", "progress": 0.5},
        )
        # VideoAgent per-scene loop will be called here

        # === Phase 6: Stitching ===
        yield StreamEvent(
            type=EventType.STATUS,
            data={"phase": "stitching", "progress": 0.9},
        )
        # StitchAgent will be called here

        # === Phase 7: Feedback ===
        session.update(status=SessionStatus.FEEDBACK_WAIT)
        yield StreamEvent(
            type=EventType.FEEDBACK_REQUEST,
            data={
                "options": ["accept", "reject", "modify", "terminate", "pause"],
                "session_id": session.session_id,
            },
        )

    async def handle_feedback(
        self,
        session_id: str,
        feedback: FeedbackAction,
    ) -> AsyncIterator[StreamEvent]:
        """Handle HITL feedback and continue/modify/finalize."""
        session = self._session_manager.get_session(session_id)
        if not session:
            yield StreamEvent(
                type=EventType.ERROR,
                data={"code": "SESSION_NOT_FOUND"},
            )
            return

        session.feedback_history.append(feedback)

        if feedback.action == ActionType.ACCEPT:
            session.update(status=SessionStatus.COMPLETED)
            yield StreamEvent(
                type=EventType.STATUS,
                data={"phase": "finalized", "message": "Story accepted!"},
            )

        elif feedback.action == ActionType.TERMINATE:
            session.update(status=SessionStatus.COMPLETED)
            yield StreamEvent(
                type=EventType.STATUS,
                data={"phase": "terminated", "message": "Story finalized with current assets."},
            )

        elif feedback.action == ActionType.PAUSE:
            session.update(status=SessionStatus.PAUSED)
            await self._session_manager.save_session(session_id)
            yield StreamEvent(
                type=EventType.STATUS,
                data={
                    "phase": "paused",
                    "session_id": session_id,
                    "message": "Session paused. Resume anytime with your session ID.",
                },
            )

        elif feedback.action == ActionType.MODIFY:
            session.update(status=SessionStatus.MODIFYING, iteration=session.iteration + 1)
            yield StreamEvent(
                type=EventType.STATUS,
                data={"phase": "modifying", "target_scene": feedback.target_scene},
            )

            # Revise script
            if session.script:
                revised_script = await self._director.revise_script(session.script, feedback)
                session.update(script=revised_script)

                yield StreamEvent(
                    type=EventType.SCRIPT,
                    data={
                        "title": revised_script.title,
                        "scene_count": revised_script.scene_count,
                        "revised": True,
                    },
                )

                # Re-run asset generation for modified scenes
                async for event in self._run_asset_generation(session, revised_script):
                    yield event

        elif feedback.action == ActionType.REJECT:
            session.update(status=SessionStatus.GENERATING, iteration=session.iteration + 1)
            yield StreamEvent(
                type=EventType.STATUS,
                data={"phase": "regenerating", "reason": feedback.reason},
            )

            # Full regeneration with feedback context
            if session.context:
                context = FullContext(**session.context)
                if feedback.reason:
                    context.additional_instructions += f"\nUser rejected previous version: {feedback.reason}"
                async for event in self._run_from_scripting(session, context):
                    yield event
