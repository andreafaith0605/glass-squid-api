"""Authentication middleware for bearer token validation."""
from functools import wraps
from flask import request, g
from api.utils.config import get_config
from api.utils.envelope import error
from api.utils.opcodes import OpCode


def require_bearer_token(f):
    """Decorator to require valid bearer token on protected routes."""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return error(OpCode.UNAUTHORIZED, "Missing or invalid Authorization header").to_dict(), 401

        token = auth_header[7:]  # Remove "Bearer "
        expected_token = get_config()["bearer_token"]

        if token != expected_token:
            return error(OpCode.UNAUTHORIZED, "Invalid bearer token").to_dict(), 401

        g.actor_uuid = token  # In real impl, decode JWT to get user UUID
        return f(*args, **kwargs)
    return decorated


def optional_bearer_token(f):
    """Decorator for routes that accept but don't require bearer token."""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            expected_token = get_config()["bearer_token"]
            if token == expected_token:
                g.actor_uuid = token
        return f(*args, **kwargs)
    return decorated
