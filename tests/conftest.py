"""Test configuration and fixtures."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Set test environment variables BEFORE importing app modules
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "sb_secret_test-service-key")
os.environ.setdefault("BEARER_TOKEN", "test-token")
os.environ.setdefault("GLASS_SQUID_API_PROXY_KEY", "test-api-proxy-key")
os.environ.setdefault("GLASS_SQUID_WEB_PROXY_KEY", "test-web-proxy-key")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ.setdefault("IDEMPOTENCY_TTL", "3600")

import pytest
from unittest.mock import MagicMock, patch

# Import the Flask app from the root app.py module
import app as flask_app_module
flask_app = flask_app_module.app


@pytest.fixture
def client():
    """Create a test client for the Flask app."""
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as client:
        yield client


@pytest.fixture
def web_proxy_headers():
    """Private headers added by the web server, not a browser."""
    return {
        "X-Glass-Squid-Api-Proxy-Key": "test-api-proxy-key",
        "X-Glass-Squid-Web-Proxy-Key": "test-web-proxy-key",
    }


@pytest.fixture
def mock_supabase():
    """Mock the Supabase service creation and health_check."""
    with patch("api.services.supabase.get_supabase_service") as mock_get:
        mock_service = MagicMock()
        mock_service.client = MagicMock()
        mock_service.health_check.return_value = True
        mock_get.return_value = mock_service
        yield mock_service


@pytest.fixture
def mock_idempotency_store():
    """Mock the idempotency store."""
    with patch("api.services.idempotency_middleware.idempotency_store") as mock:
        mock.check_and_store.return_value = (False, ({"data": {}, "feedback": {"opCode": "OK", "message": "OK"}}, 200))
        yield mock


@pytest.fixture(autouse=True)
def reset_config():
    """Reset config cache between tests."""
    from api.utils.config import get_config
    get_config.cache_clear()
    # Also clear the supabase service singleton
    import api.services.supabase
    api.services.supabase._supabase_service = None
    from api.utils.idempotency import idempotency_store
    idempotency_store.clear()
    yield
    get_config.cache_clear()
    api.services.supabase._supabase_service = None
    idempotency_store.clear()
