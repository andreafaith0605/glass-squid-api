"""Health endpoint behavior."""
from api.services.supabase import supabase_service
from api.utils.envelope import error, success
from api.utils.opcodes import OpCode


def health_check():
    """Report API and database health."""
    try:
        database_connected = supabase_service.health_check()
    except Exception:
        database_connected = False

    if database_connected:
        return success(data={"status": "ok", "database": "connected"}, op_code=OpCode.OK, message="Service healthy").to_dict(), 200
    return error(OpCode.INTERNAL_ERROR, "Database connection failed", data={"status": "degraded", "database": "disconnected"}).to_dict(), 503
