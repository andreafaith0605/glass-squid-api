"""CORS middleware for allow-list origins."""
from flask import request
from api.utils.config import get_config


def cors_middleware(app):
    """Add CORS headers to all responses based on allow-list."""

    @app.after_request
    def add_cors_headers(response):
        config = get_config()
        allowed_origins = config["cors_origins"]

        origin = request.headers.get("Origin")
        if origin and origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, Idempotency-Key"
            response.headers["Access-Control-Max-Age"] = "86400"

        if request.method == "OPTIONS":
            response.status_code = 204

        return response

    return app