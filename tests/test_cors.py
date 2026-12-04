"""Tests for CORS middleware."""
import pytest


class TestCORS:
    """Tests for CORS headers."""

    def test_cors_allowed_origin(self, client, mock_supabase, monkeypatch):
        """Allowed origin gets CORS headers."""
        monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")

        import importlib
        import api.utils.config
        importlib.reload(api.utils.config)
        # Clear the cache
        api.utils.config.get_config.cache_clear()

        response = client.get(
            "/api/health",
            headers={"Origin": "https://app.example.com"}
        )
        assert response.status_code == 200
        assert response.headers.get("Access-Control-Allow-Origin") == "https://app.example.com"
        assert response.headers.get("Access-Control-Allow-Credentials") == "true"

    def test_cors_disallowed_origin(self, client, mock_supabase, monkeypatch):
        """Disallowed origin doesn't get CORS headers."""
        monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")

        import importlib
        import api.utils.config
        importlib.reload(api.utils.config)
        api.utils.config.get_config.cache_clear()

        response = client.get(
            "/api/health",
            headers={"Origin": "https://evil.com"}
        )
        assert response.status_code == 200
        assert response.headers.get("Access-Control-Allow-Origin") != "https://evil.com"

    def test_options_preflight(self, client, mock_supabase, monkeypatch):
        """OPTIONS preflight returns 204 with CORS headers."""
        monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")

        import importlib
        import api.utils.config
        importlib.reload(api.utils.config)
        api.utils.config.get_config.cache_clear()

        response = client.options(
            "/api/health",
            headers={
                "Origin": "https://app.example.com",
                "Access-Control-Request-Method": "POST"
            }
        )
        assert response.status_code == 204
        assert response.headers.get("Access-Control-Allow-Origin") == "https://app.example.com"