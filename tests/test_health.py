"""Tests for health check endpoint."""
import pytest
from api.utils.envelope import success
from api.utils.opcodes import OpCode


class TestHealthEndpoint:
    """Tests for GET /api/health."""

    def test_health_ok(self, client, mock_supabase):
        """Health check returns OK when database is connected."""
        mock_supabase.health_check.return_value = True

        response = client.get("/api/health")
        assert response.status_code == 200

        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.OK
        assert data["data"]["status"] == "ok"
        assert data["data"]["database"] == "connected"

    def test_health_degraded(self, client, mock_supabase):
        """Health check returns degraded when database is disconnected."""
        mock_supabase.health_check.return_value = False

        response = client.get("/api/health")
        assert response.status_code == 503

        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.INTERNAL_ERROR
        assert data["data"]["status"] == "degraded"
        assert data["data"]["database"] == "disconnected"

    def test_health_response_envelope(self, client, mock_supabase):
        """Health check uses standard response envelope."""
        mock_supabase.health_check.return_value = True

        response = client.get("/api/health")
        data = response.get_json()

        assert "data" in data
        assert "feedback" in data
        assert "opCode" in data["feedback"]
        assert "message" in data["feedback"]
