"""Flask application entry point for Vercel deployment."""
import os
import logging
from flask import Flask, request
from api.utils.config import get_config, validate_config
from api.services.cors import cors_middleware
from api.routes.health import health_bp
from api.routes.organizations import org_bp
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

# Validate config on startup
missing = validate_config()
if missing:
    logger.warning(f"Missing config (OK for local dev): {', '.join(missing)}")

# Create Flask app
app = Flask(__name__)

# Apply CORS middleware
cors_middleware(app)

# Register blueprints
app.register_blueprint(health_bp)
app.register_blueprint(org_bp)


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


if __name__ == "__main__":
    # Local development only
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
