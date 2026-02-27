"""
Unit tests — Session Management.
"""

import pytest
from app.core.session import SessionManager, SessionState, SessionStatus


class TestSessionState:
    """Test session state model."""

    def test_create_default(self):
        state = SessionState()
        assert state.status == SessionStatus.IDLE
        assert state.prompt == ""
        assert state.iteration == 0

    def test_update(self):
        state = SessionState()
        state.update(status=SessionStatus.SCRIPTING, prompt="Test prompt")
        assert state.status == SessionStatus.SCRIPTING
        assert state.prompt == "Test prompt"

    def test_to_persistence_dict(self):
        state = SessionState(prompt="Test", status=SessionStatus.GENERATING)
        data = state.to_persistence_dict()
        assert data["prompt"] == "Test"
        assert data["status"] == "generating"
        assert "last_frame" not in data  # Should be excluded


class TestSessionManager:
    """Test session manager lifecycle."""

    def test_create_session(self):
        manager = SessionManager()
        session = manager.create_session(prompt="Hello")
        assert session.prompt == "Hello"
        assert session.session_id

    def test_get_session(self):
        manager = SessionManager()
        session = manager.create_session()
        retrieved = manager.get_session(session.session_id)
        assert retrieved is not None
        assert retrieved.session_id == session.session_id

    def test_get_nonexistent_session(self):
        manager = SessionManager()
        assert manager.get_session("nonexistent") is None

    def test_update_session(self):
        manager = SessionManager()
        session = manager.create_session()
        result = manager.update_session(
            session.session_id,
            status=SessionStatus.FEEDBACK_WAIT,
        )
        assert result is not None
        assert result.status == SessionStatus.FEEDBACK_WAIT

    def test_delete_session(self):
        manager = SessionManager()
        session = manager.create_session()
        assert manager.delete_session(session.session_id) is True
        assert manager.get_session(session.session_id) is None

    def test_active_session_count(self):
        manager = SessionManager()
        manager.create_session()
        manager.create_session()
        s3 = manager.create_session()
        manager.update_session(s3.session_id, status=SessionStatus.COMPLETED)

        assert manager.active_session_count == 2
