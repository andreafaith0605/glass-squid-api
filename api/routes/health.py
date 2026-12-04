"""Health check route."""
from flask import Blueprint
from api.services.supabase import supabase_service
from api.utils.envelope import success, error
from api.utils.opcodes import OpCode

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    db_healthy = supabase_service.health_check()

    if db_healthy:
        return success(
            data={"status": "ok", "database": "connected"},
            op_code=OpCode.OK,
            message="Service healthy"
        ).to_dict(), 200
    else:
        return error(
            OpCode.INTERNAL_ERROR,
            "Database connection failed",
            data={"status": "degraded", "database": "disconnected"}
        ).to_dict(), 503
