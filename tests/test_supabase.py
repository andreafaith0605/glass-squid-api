"""Tests for Supabase server-key validation."""
import base64
import json
from unittest.mock import patch

import pytest

from api.services.supabase import get_supabase
from api.utils.config import get_config


def _legacy_key(role: str) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).decode().rstrip("=")
    return f"header.{payload}.signature"


@pytest.mark.parametrize("key", ["sb_secret_server-key", _legacy_key("service_role")])
def test_get_supabase_accepts_server_keys(monkeypatch, key):
    monkeypatch.setenv("SUPABASE_KEY", key)
    get_config.cache_clear()
    with patch("api.services.supabase.create_client") as create_client:
        get_supabase(require_server_key=True)
    create_client.assert_called_once_with("https://test.supabase.co", key)


@pytest.mark.parametrize("key", ["sb_publishable_browser-key", _legacy_key("anon")])
def test_get_supabase_rejects_non_server_keys_without_echoing_them(monkeypatch, key):
    monkeypatch.setenv("SUPABASE_KEY", key)
    get_config.cache_clear()
    with pytest.raises(ValueError) as exc_info:
        get_supabase(require_server_key=True)
    assert key not in str(exc_info.value)
