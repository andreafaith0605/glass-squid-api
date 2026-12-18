"""Flask application entry point for Vercel deployment."""
import os
import logging
from flask import Flask, request
from api.utils.config import get_config, validate_config
from api.services.cors import cors_middleware
from api.services.auth import require_bearer_token
from api.services.auth_session import current_account, start_session
from api.services.proxy_auth import require_web_proxy
from api.services.health import health_check
from api.services.idempotency_middleware import idempotent
from api.services.organizations import create_organization, list_organizations
from api.utils.envelope import error
from api.utils.opcodes import OpCode
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)
# Dependency URLs can include private account and organization identifiers.
logging.getLogger("httpx").setLevel(logging.WARNING)

# Validate config on startup
missing = validate_config()
if missing:
    logger.warning(f"Missing config (OK for local dev): {', '.join(missing)}")

# Create Flask app
app = Flask(__name__)

# Apply CORS middleware
cors_middleware(app)

@app.before_request
def log_request():
    """Log incoming requests (without sensitive data)."""
    logger.info(f"{request.method} {request.path} from {request.remote_addr}")


@app.errorhandler(Exception)
def handle_exception(e):
    """Global exception handler - logs server-side, returns generic error."""
    logger.exception("Unhandled exception: %s", e)
    return error(OpCode.INTERNAL_ERROR, "An internal error occurred").to_dict(), 500


@app.route("/", methods=["GET"])
def root():
    """Root endpoint with API info."""
    return {
        "name": "Glass Squid API",
        "version": "1.0.0",
        "health": "/api/health",
        "docs": "See CLAUDE.md for usage"
    }, 200


# Route definitions live here; endpoint behavior stays in api/services and api/utils.
app.route("/api/health", methods=["GET"])(health_check)
app.route("/api/auth/session", methods=["POST"])(start_session)
app.route("/api/auth/me", methods=["GET"])(current_account)
app.route("/api/organizations", methods=["GET"])(list_organizations)
app.route("/api/organizations", methods=["POST"])(require_web_proxy(require_bearer_token(idempotent(create_organization))))


if __name__ == "__main__":
    # Local development only
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
