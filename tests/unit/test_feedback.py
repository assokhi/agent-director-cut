"""
Unit tests — Feedback Agent + Circuit Breaker.
"""

import pytest
from app.agents.feedback_agent import (
    CircuitBreaker,
    ErrorActionHandler,
    FeedbackAgent,
    FeedbackStore,
)
from app.schemas.feedback import ActionType, FeedbackAction


class TestFeedbackStore:
    """Test feedback storage and self-learning pattern extraction."""

    @pytest.mark.asyncio
    async def test_record_and_retrieve(self):
        store = FeedbackStore()
        feedback = FeedbackAction(action=ActionType.REJECT, reason="too dark")
        await store.record_feedback("session-1", feedback)

        history = store.get_history("session-1")
        assert history.total_iterations == 1

    @pytest.mark.asyncio
    async def test_improvement_context_from_rejections(self):
        store = FeedbackStore()
        await store.record_feedback(
            "session-1",
            FeedbackAction(action=ActionType.REJECT, reason="too dark"),
        )
        await store.record_feedback(
            "session-1",
            FeedbackAction(action=ActionType.REJECT, reason="boring colors"),
        )

        context = await store.get_improvement_context("session-1")
        assert "AVOID" in context
        assert "too dark" in context
        assert "boring colors" in context


class TestFeedbackAgent:
    """Test feedback action processing."""

    @pytest.mark.asyncio
    async def test_process_accept(self):
        agent = FeedbackAgent()
        result = await agent.process_feedback(
            "session-1",
            FeedbackAction(action=ActionType.ACCEPT),
        )
        assert result["action"] == "finalize"

    @pytest.mark.asyncio
    async def test_process_reject(self):
        agent = FeedbackAgent()
        result = await agent.process_feedback(
            "session-1",
            FeedbackAction(action=ActionType.REJECT, reason="too slow"),
        )
        assert result["action"] == "regenerate_all"

    @pytest.mark.asyncio
    async def test_process_modify_with_scene(self):
        agent = FeedbackAgent()
        result = await agent.process_feedback(
            "session-1",
            FeedbackAction(
                action=ActionType.MODIFY,
                target_scene=2,
                details="Make brighter",
            ),
        )
        assert result["action"] == "regenerate_scene"
        assert result["target_scenes"] == [2]

    def test_should_suggest_restart(self):
        agent = FeedbackAgent()
        # Record enough feedback to suggest restart
        import asyncio
        for i in range(5):
            asyncio.get_event_loop().run_until_complete(
                agent.process_feedback(
                    "session-1",
                    FeedbackAction(action=ActionType.REJECT, reason="no good"),
                )
            )
        assert agent.should_suggest_restart("session-1", max_iterations=5) is True


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    @pytest.mark.asyncio
    async def test_closed_state_allows_calls(self):
        cb = CircuitBreaker(failure_threshold=3)
        result = await cb.call(self._succeeding_func)
        assert result == "ok"
        assert cb.state == "CLOSED"

    @pytest.mark.asyncio
    async def test_opens_after_threshold_failures(self):
        cb = CircuitBreaker(failure_threshold=3, reset_timeout=60)
        for _ in range(3):
            with pytest.raises(ValueError):
                await cb.call(self._failing_func)
        assert cb.state == "OPEN"

    @pytest.mark.asyncio
    async def test_open_state_rejects_calls(self):
        from app.core.errors import CircuitOpenError
        cb = CircuitBreaker(failure_threshold=1)
        with pytest.raises(ValueError):
            await cb.call(self._failing_func)
        with pytest.raises(CircuitOpenError):
            await cb.call(self._succeeding_func)

    @staticmethod
    async def _succeeding_func():
        return "ok"

    @staticmethod
    async def _failing_func():
        raise ValueError("fail")


class TestErrorActionHandler:
    """Test error action handler."""

    def test_video_actions_available(self):
        handler = ErrorActionHandler()
        actions = handler.get_actions_for_capability("video")
        action_ids = [a["id"] for a in actions]
        assert "retry" in action_ids
        assert "skip" in action_ids
        assert "degrade" in action_ids

    def test_retry_config_defaults(self):
        handler = ErrorActionHandler()
        config = handler.get_retry_config("veo")
        assert config["max_retries"] == 2
        assert config["base_delay"] == 5
