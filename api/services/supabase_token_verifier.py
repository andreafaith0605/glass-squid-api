"""Verify Supabase access tokens through Supabase Auth."""
from dataclasses import dataclass
from datetime import datetime

import httpx
from gotrue.errors import AuthApiError, AuthRetryableError, AuthUnknownError

from api.services.supabase import get_supabase


AUTH_NETWORK_ERRORS = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
INVALID_TOKEN_CODES = {"bad_jwt", "no_authorization", "session_expired", "session_not_found", "user_not_found"}


@dataclass(frozen=True)
class VerifiedSupabaseUser:
    user_id: str
    user: dict
    email_confirmed_at: datetime | None = None


class TokenVerificationError(Exception):
    """Authentication failures, safe to map to an HTTP response."""

    status_code = 401
    message = "Invalid or expired access token"


class TokenVerificationUnavailable(TokenVerificationError):
    status_code = 503
    message = "Authentication service unavailable"


class TokenVerificationInternalError(TokenVerificationError):
    status_code = 500
    message = "Unable to verify access token"


def verify_supabase_access_token(jwt: str) -> VerifiedSupabaseUser:
    """Verify a bearer access token remotely and return its trusted user identity."""
    if not isinstance(jwt, str) or not jwt.strip() or any(c.isspace() for c in jwt):
        raise TokenVerificationError()

    try:
        response = get_supabase().auth.get_user(jwt)
    except AuthApiError as exc:
        if exc.status == 429 or 500 <= exc.status <= 599:
            raise TokenVerificationUnavailable() from None
        if exc.code == "invalid_api_key" or exc.message == "Invalid API key":
            raise TokenVerificationInternalError() from None
        if exc.status == 401 or (400 <= exc.status < 500 and exc.code in INVALID_TOKEN_CODES):
            raise TokenVerificationError() from None
        raise TokenVerificationInternalError() from None
    except AuthRetryableError as exc:
        # GoTrue also wraps malformed responses and validation errors as status 0.
        if exc.status == 429 or 500 <= exc.status <= 599 or isinstance(exc.__context__, AUTH_NETWORK_ERRORS):
            raise TokenVerificationUnavailable() from None
        raise TokenVerificationInternalError() from None
    except AuthUnknownError as exc:
        upstream = exc.__context__
        if isinstance(upstream, httpx.HTTPStatusError):
            status = upstream.response.status_code
            if status == 429 or 500 <= status <= 599:
                raise TokenVerificationUnavailable() from None
        raise TokenVerificationInternalError() from None
    except AUTH_NETWORK_ERRORS:
        raise TokenVerificationUnavailable() from None
    except Exception:
        raise TokenVerificationInternalError() from None

    auth_user = getattr(response, "user", None)
    user_id = getattr(auth_user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        raise TokenVerificationInternalError()
    return VerifiedSupabaseUser(
        user_id=user_id,
        user={"id": user_id, "email": getattr(auth_user, "email", None)},
        email_confirmed_at=getattr(auth_user, "email_confirmed_at", None),
    )
