"""Tests for authentication middleware."""
import pytest
from api.utils.opcodes import OpCode


class TestAuthMiddleware:
    """Tests for bearer token authentication."""

    def test_missing_auth_header(self, client, web_proxy_headers):
        """Request without Authorization header returns 401."""
        response = client.get("/api/organizations", headers=web_proxy_headers)
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_auth_scheme(self, client, web_proxy_headers):
        """Request with invalid auth scheme returns 401."""
        response = client.get(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Basic invalid"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_token(self, client, web_proxy_headers):
        """Request with invalid bearer token returns 401."""
        response = client.get(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Bearer wrong-token"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_valid_token(self, client, monkeypatch, web_proxy_headers):
        """Request with valid bearer token succeeds."""
        monkeypatch.setenv("BEARER_TOKEN", "test-token")

        response = client.get(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Bearer test-token"}
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.OK

    def test_direct_web_only_route_is_rejected(self, client):
        response = client.get("/api/organizations", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 403
        assert response.get_json()["feedback"]["opCode"] == OpCode.FORBIDDEN
