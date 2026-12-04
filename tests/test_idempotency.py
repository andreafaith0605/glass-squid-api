"""Tests for idempotency middleware."""
import pytest
from api.utils.opcodes import OpCode


class TestIdempotency:
    """Tests for idempotent write operations."""

    def test_missing_idempotency_key(self, client, monkeypatch, mock_supabase):
        """Write request without Idempotency-Key returns 400."""
        monkeypatch.setenv("BEARER_TOKEN", "test-token")

        import importlib
        import api.services.auth
        importlib.reload(api.services.auth)
        import api.routes.organizations
        importlib.reload(api.routes.organizations)

        response = client.post(
            "/api/organizations",
            headers={"Authorization": "Bearer test-token"},
            json={"name": "Test Org"}
        )
        assert response.status_code == 400
        data = response.get_json()
        assert data["feedback"]["opCode"] == OpCode.BAD_REQUEST

    def test_idempotent_replay(self, client, monkeypatch, mock_supabase, mock_idempotency_store):
        """Repeated request with same Idempotency-Key returns IDEMPOTENT_REPLAY."""
        monkeypatch.setenv("BEARER_TOKEN", "test-token")

        import importlib
        import api.services.auth
        importlib.reload(api.services.auth)
        import api.routes.organizations
        importlib.reload(api.routes.organizations)

        # First request
        response1 = client.post(
            "/api/organizations",
            headers={
                "Authorization": "Bearer test-token",
                "Idempotency-Key": "key-123"
            },
            json={"name": "Test Org"}
        )
        assert response1.status_code == 201

        # Second request with same key
        mock_idempotency_store.check_and_store.return_value = (
            True,
            ({"data": {"organization": {"uuid": "stub-uuid", "name": "Test Org"}}, "feedback": {"opCode": "CREATED", "message": "Resource created"}}, 201)
        )

        response2 = client.post(
            "/api/organizations",
            headers={
                "Authorization": "Bearer test-token",
                "Idempotency-Key": "key-123"
            },
            json={"name": "Test Org"}
        )
        assert response2.status_code == 201
        data = response2.get_json()
        assert data["feedback"]["opCode"] == OpCode.IDEMPOTENT_REPLAY

    def test_get_request_no_idempotency_key(self, client, mock_supabase):
        """GET requests don't require Idempotency-Key."""
        response = client.get("/api/health")
        assert response.status_code == 200