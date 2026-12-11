"""Idempotency middleware for write operations."""
from copy import deepcopy
from functools import wraps
from flask import g, request
from api.utils.idempotency import idempotency_store
from api.utils.envelope import error
from api.utils.opcodes import OpCode


def _replay_response(response):
    """Return a stored result without changing the stored original."""
    data, status_code = deepcopy(response)
    if isinstance(data, dict) and isinstance(data.get("feedback"), dict):
        data["feedback"]["opCode"] = OpCode.IDEMPOTENT_REPLAY.value
        data["feedback"]["message"] = "Duplicate request accepted"
    return data, status_code


def idempotent(f):
    """
    Decorator for write endpoints to make them idempotent.
    Requires Idempotency-Key header on write requests.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return f(*args, **kwargs)

        idempotency_key = request.headers.get("Idempotency-Key")
        if not idempotency_key:
            return error(OpCode.BAD_REQUEST, "Idempotency-Key header required for write operations").to_dict(), 400

        # Claim before executing the handler.  Scope the claim to the verified
        # actor so a key supplied by one account cannot replay another
        # account's write.
        actor_uuid = getattr(g, "actor_uuid", "anonymous")
        full_key = f"{actor_uuid}:{request.method}:{request.path}:{idempotency_key}"

        is_owner, stored_response = idempotency_store.claim(full_key)
        if not is_owner:
            return _replay_response(stored_response)

        try:
            response = f(*args, **kwargs)
            result = response if isinstance(response, tuple) else (response, 200)
            idempotency_store.store_result(full_key, result)
            return response
        except Exception:
            idempotency_store.release(full_key)
            raise

    return decorated
