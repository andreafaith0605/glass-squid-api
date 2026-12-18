"""Supabase user authentication and Hayag account access for Flask routes."""
from functools import wraps
import logging
import re
from time import monotonic
from uuid import UUID, uuid4

from flask import request
import httpx
from postgrest.exceptions import APIError
from werkzeug.exceptions import BadRequest

from api.services.proxy_auth import web_proxy_allowed
from api.services.supabase import get_supabase
from api.services.supabase_token_verifier import TokenVerificationError, verify_supabase_access_token
from api.utils.envelope import error
from api.utils.opcodes import OpCode


logger = logging.getLogger(__name__)
BEARER = re.compile(r"Bearer +([A-Za-z0-9._~+/-]+=*)", re.IGNORECASE | re.ASCII)
DATABASE_UNAVAILABLE_CODES = {
    "PGRST000", "PGRST001", "PGRST002", "PGRST003", "53300", "57014",
    "57P01", "57P02", "57P03", "429", "502", "503", "504",
}


def _request_id():
    supplied = request.headers.get("X-Request-ID", "")
    try:
        canonical = str(UUID(supplied))
    except ValueError:
        return str(uuid4())
    return canonical if supplied == canonical else str(uuid4())


def _database_unavailable():
    return error(OpCode.INTERNAL_ERROR, "Hayag data service is temporarily unavailable."), 503


def _internal_error(exc, request_id):
    logger.error("User API failed request_id=%s error_type=%s", request_id, type(exc).__name__)
    return error(OpCode.INTERNAL_ERROR, "An internal error occurred."), 500


def _authenticate(handler, args, kwargs):
    if not web_proxy_allowed(allow_direct=True):
        return error(OpCode.FORBIDDEN, "Invalid web proxy credentials."), 403
    authorization = BEARER.fullmatch(request.headers.get("Authorization", ""))
    if authorization is None:
        return error(OpCode.UNAUTHORIZED, "A Supabase access token is required."), 401
    if request.content_length or request.stream.read(1):
        return error(OpCode.BAD_REQUEST, "This request must not include a body."), 400

    user = verify_supabase_access_token(authorization.group(1))
    return handler(user, *args, **kwargs)


def supabase_user_required(handler):
    """Authenticate a user and attach safe response headers and error envelopes."""
    @wraps(handler)
    def wrapped(*args, **kwargs):
        started_at = monotonic()
        request_id = _request_id()
        try:
            envelope, status = _authenticate(handler, args, kwargs)
        except TokenVerificationError as exc:
            if exc.status_code == 401:
                envelope, status = error(OpCode.UNAUTHORIZED, "The Supabase session is invalid or expired."), 401
            elif exc.status_code == 503:
                envelope, status = error(OpCode.INTERNAL_ERROR, "Authentication service is temporarily unavailable."), 503
            else:
                envelope, status = _internal_error(exc, request_id)
        except APIError as exc:
            code = str(exc.code or "")
            if code in DATABASE_UNAVAILABLE_CODES or code.startswith("08"):
                envelope, status = _database_unavailable()
            else:
                envelope, status = _internal_error(exc, request_id)
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            envelope, status = _database_unavailable()
        except BadRequest:
            envelope, status = error(OpCode.BAD_REQUEST, "This request must not include a body."), 400
        except Exception as exc:
            envelope, status = _internal_error(exc, request_id)

        logger.info("User API route=%s request_id=%s status=%s duration_ms=%.0f",
                    request.path, request_id, status, (monotonic() - started_at) * 1000)
        return envelope.to_dict(), status, {"X-Request-ID": request_id, "Cache-Control": "no-store"}

    return wrapped


def linked_account_required(handler):
    """Read the linked account by Auth UUID without resolving via email."""
    @supabase_user_required
    @wraps(handler)
    def wrapped(user, *args, **kwargs):
        auth_uuid = str(UUID(user.user_id))
        db = get_supabase(require_server_key=True)
        rows = (
            db.table("account").select("uuid,archived_at")
            .eq("auth_user_uuid", auth_uuid).limit(2).execute().data
        )
        if not rows:
            return error(OpCode.NOT_FOUND, "No Hayag account is linked to this authenticated user."), 404
        if len(rows) != 1:
            raise ValueError("Unexpected number of linked accounts")
        if rows[0]["archived_at"] is not None:
            return error(OpCode.FORBIDDEN, "This account is archived."), 403

        return handler(db, str(UUID(rows[0]["uuid"])), *args, **kwargs)

    return wrapped
