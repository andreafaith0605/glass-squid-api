from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from gotrue.errors import AuthApiError

from api.services.supabase_token_verifier import (
    TokenVerificationError, TokenVerificationInternalError,
    TokenVerificationUnavailable, verify_supabase_access_token,
)


def test_verifies_token_via_supabase_auth_and_returns_normalized_user():
    client = SimpleNamespace(auth=SimpleNamespace(get_user=patch))
    client.auth.get_user = __import__("unittest.mock", fromlist=["Mock"]).Mock(
        return_value=SimpleNamespace(user=SimpleNamespace(id="uuid-1", email="a@example.com"))
    )
    with patch("api.services.supabase_token_verifier.get_supabase", return_value=client):
        result = verify_supabase_access_token("access.jwt.token")
    client.auth.get_user.assert_called_once_with("access.jwt.token")
    assert result.user_id == "uuid-1"
    assert result.user == {"id": "uuid-1", "email": "a@example.com"}


@pytest.mark.parametrize("token", [None, "", "  ", "header.payload.signature with-space"])
def test_rejects_missing_or_malformed_tokens(token):
    with pytest.raises(TokenVerificationError) as exc:
        verify_supabase_access_token(token)
    assert exc.value.status_code == 401


@pytest.mark.parametrize("status", [401, 403])
@pytest.mark.parametrize("message", ["invalid", "expired"])
def test_invalid_expired_or_forbidden_auth_token_is_401(status, message):
    with patch("api.services.supabase_token_verifier.get_supabase") as get_client:
        get_client.return_value.auth.get_user.side_effect = AuthApiError(message, status, "bad_jwt")
        with pytest.raises(TokenVerificationError) as exc:
            verify_supabase_access_token("bad.token.value")
    assert exc.value.status_code == 401


@pytest.mark.parametrize("status", [500, 503, 429])
def test_temporary_auth_api_failure_is_503(status):
    with patch("api.services.supabase_token_verifier.get_supabase") as get_client:
        get_client.return_value.auth.get_user.side_effect = AuthApiError("sensitive response", status, "error")
        with pytest.raises(TokenVerificationUnavailable) as exc:
            verify_supabase_access_token("access.jwt.token")
    assert exc.value.status_code == 503
    assert "sensitive response" not in str(exc.value)


def test_unexpected_auth_api_status_is_sanitized_500():
    with patch("api.services.supabase_token_verifier.get_supabase") as get_client:
        get_client.return_value.auth.get_user.side_effect = AuthApiError("sensitive response", 400, "error")
        with pytest.raises(TokenVerificationInternalError) as exc:
            verify_supabase_access_token("access.jwt.token")
    assert exc.value.status_code == 500
    assert "sensitive response" not in str(exc.value)


def test_network_failure_is_503():
    with patch("api.services.supabase_token_verifier.get_supabase") as get_client:
        get_client.return_value.auth.get_user.side_effect = httpx.TimeoutException("secret detail")
        with pytest.raises(TokenVerificationUnavailable) as exc:
            verify_supabase_access_token("access.jwt.token")
    assert exc.value.status_code == 503
    assert "secret detail" not in str(exc.value)


def test_unexpected_exception_is_sanitized_500():
    with patch("api.services.supabase_token_verifier.get_supabase") as get_client:
        get_client.return_value.auth.get_user.side_effect = RuntimeError("secret detail")
        with pytest.raises(TokenVerificationInternalError) as exc:
            verify_supabase_access_token("access.jwt.token")
    assert exc.value.status_code == 500
    assert "secret detail" not in str(exc.value)
