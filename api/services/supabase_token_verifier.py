"""Verify Supabase access tokens through Supabase Auth."""
from dataclasses import dataclass

import httpx
from gotrue.errors import AuthApiError

from api.services.supabase import get_supabase


@dataclass(frozen=True)
class VerifiedSupabaseUser:
    user_id: str
    user: dict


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
        status = getattr(exc, "status", None)
        if status in (401, 403):
            raise TokenVerificationError() from None
        if status == 429 or (isinstance(status, int) and 500 <= status <= 599):
            raise TokenVerificationUnavailable() from None
        raise TokenVerificationInternalError() from None
    except (httpx.TimeoutException, httpx.NetworkError):
        raise TokenVerificationUnavailable() from None
    except Exception:
        raise TokenVerificationInternalError() from None

    auth_user = getattr(response, "user", None)
    user_id = getattr(auth_user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        raise TokenVerificationInternalError()
    return VerifiedSupabaseUser(user_id=user_id, user={"id": user_id, "email": getattr(auth_user, "email", None)})
