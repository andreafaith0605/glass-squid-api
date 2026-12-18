"""Tests for authentication middleware."""
from api.utils.opcodes import OpCode


class TestAuthMiddleware:
    """Tests for bearer token authentication."""

    def test_missing_auth_header(self, client, web_proxy_headers):
        """Request without Authorization header returns 401."""
        response = client.post("/api/organizations", headers=web_proxy_headers)
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_auth_scheme(self, client, web_proxy_headers):
        """Request with invalid auth scheme returns 401."""
        response = client.post(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Basic invalid"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_invalid_token(self, client, web_proxy_headers):
        """Request with invalid bearer token returns 401."""
        response = client.post(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Bearer wrong-token"}
        )
        assert response.status_code == 401
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.UNAUTHORIZED

    def test_valid_token(self, client, monkeypatch, web_proxy_headers):
        """Request with valid bearer token succeeds."""
        monkeypatch.setenv("BEARER_TOKEN", "test-token")

        response = client.post(
            "/api/organizations",
            headers={**web_proxy_headers, "Authorization": "Bearer test-token",
                     "Idempotency-Key": "valid-organization-test"},
            json={"name": "Test organization"},
        )
        assert response.status_code == 201
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.CREATED

    def test_direct_web_only_route_is_rejected(self, client):
        response = client.post("/api/organizations", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 403
        assert response.get_json()["feedback"]["opCode"] == OpCode.FORBIDDEN
