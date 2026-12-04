"""Operation code registry for API responses."""
from enum import Enum


class OpCode(str, Enum):
    """Standard operation codes for all API responses."""
    OK = "OK"
    CREATED = "CREATED"
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    UNPROCESSABLE = "UNPROCESSABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    IDEMPOTENT_REPLAY = "IDEMPOTENT_REPLAY"


OPCODE_MESSAGES = {
    OpCode.OK: "Request successful",
    OpCode.CREATED: "Resource created",
    OpCode.BAD_REQUEST: "Invalid request",
    OpCode.UNAUTHORIZED: "Authentication required",
    OpCode.FORBIDDEN: "Access denied",
    OpCode.NOT_FOUND: "Resource not found",
    OpCode.CONFLICT: "Resource conflict",
    OpCode.UNPROCESSABLE: "Validation failed",
    OpCode.INTERNAL_ERROR: "Server error",
    OpCode.IDEMPOTENT_REPLAY: "Duplicate request accepted",
}


def get_message(op_code: OpCode) -> str:
    """Get the standard message for an operation code."""
    return OPCODE_MESSAGES.get(op_code, "Unknown operation code")
