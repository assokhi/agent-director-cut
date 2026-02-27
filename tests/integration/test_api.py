"""
Integration test — API health check and WebSocket protocol.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app


class TestAPI:
    """Test REST API endpoints."""

    def setup_method(self):
        self.client = TestClient(app)

    def test_health_check(self):
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "creative-director"

    def test_create_session(self):
        response = self.client.post("/api/sessions")
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["status"] == "created"

    def test_get_session(self):
        # Create session first
        create_resp = self.client.post("/api/sessions")
        session_id = create_resp.json()["session_id"]

        response = self.client.get(f"/api/sessions/{session_id}")
        assert response.status_code == 200


class TestWebSocket:
    """Test WebSocket protocol."""

    def setup_method(self):
        self.client = TestClient(app)

    def test_websocket_connect_sends_session(self):
        with self.client.websocket_connect("/ws/story") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "session"
            assert "session_id" in msg["data"]

    def test_websocket_empty_prompt_error(self):
        with self.client.websocket_connect("/ws/story") as ws:
            ws.receive_json()  # session
            ws.send_json({"type": "start", "prompt": ""})
            msg = ws.receive_json()
            assert msg["type"] == "error"
            assert msg["data"]["code"] == "EMPTY_PROMPT"

    def test_websocket_start_sends_status(self):
        with self.client.websocket_connect("/ws/story") as ws:
            ws.receive_json()  # session
            ws.send_json({"type": "start", "prompt": "A beautiful sunset"})
            msg = ws.receive_json()
            assert msg["type"] == "status"

    def test_websocket_unknown_type(self):
        with self.client.websocket_connect("/ws/story") as ws:
            ws.receive_json()  # session
            ws.send_json({"type": "nonexistent"})
            msg = ws.receive_json()
            assert msg["type"] == "error"
            assert msg["data"]["code"] == "UNKNOWN_TYPE"
