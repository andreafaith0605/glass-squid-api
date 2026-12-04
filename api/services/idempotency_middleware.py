"""Idempotency middleware for write operations."""
from functools import wraps
from flask import request, g
from api.utils.idempotency import idempotency_store
from api.utils.envelope import success
from api.utils.opcodes import OpCode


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
            from api.utils.envelope import error
            return error(OpCode.BAD_REQUEST, "Idempotency-Key header required for write operations").to_dict(), 400

        # Generate a unique key combining the idempotency key with the route
        full_key = f"{request.path}:{idempotency_key}"

        # Execute the function and capture response
        response = f(*args, **kwargs)

        # Handle both tuple (response, status) and just response
        if isinstance(response, tuple):
            resp_data, status_code = response
        else:
            resp_data, status_code = response, 200

        # Check and store for idempotency
        is_replay, stored_response = idempotency_store.check_and_store(full_key, (resp_data, status_code))

        if is_replay:
            # Return stored response with IDEMPOTENT_REPLAY opcode
            stored_data, stored_status = stored_response
            if isinstance(stored_data, dict) and "feedback" in stored_data:
                stored_data["feedback"]["opCode"] = OpCode.IDEMPOTENT_REPLAY.value
                stored_data["feedback"]["message"] = "Duplicate request accepted"
            return stored_data, stored_status

        return response

    return decorated
