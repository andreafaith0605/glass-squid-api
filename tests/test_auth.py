"""Tests for authentication middleware."""
import pytest
from api.utils.opcodes import OpCode


class TestAuthMiddleware:
    """Tests for bearer token authentication."""

    def test_missing_auth_header(self, client):
        """Request without Authorization header returns 401."""
        response = client.get("/api/organizations")
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_auth_scheme(self, client):
        """Request with invalid auth scheme returns 401."""
        response = client.get(
            "/api/organizations",
            headers={"Authorization": "Basic invalid"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_token(self, client):
        """Request with invalid bearer token returns 401."""
        response = client.get(
            "/api/organizations",
            headers={"Authorization": "Bearer wrong-token"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_valid_token(self, client, monkeypatch):
        """Request with valid bearer token succeeds."""
        monkeypatch.setenv("BEARER_TOKEN", "test-token")

        # Need to reimport to pick up new env var
        import importlib
        import api.services.auth
        importlib.reload(api.services.auth)
        import api.routes.organizations
        importlib.reload(api.routes.organizations)

        response = client.get(
            "/api/organizations",
            headers={"Authorization": "Bearer test-token"}
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.OK