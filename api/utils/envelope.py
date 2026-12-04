"""Standard response envelope for all API responses."""
from dataclasses import dataclass, asdict
from typing import Any, Optional
from api.utils.opcodes import OpCode, get_message


@dataclass
class Feedback:
    """Feedback portion of the response envelope."""
    opCode: str
    message: str

    @classmethod
    def from_opcode(cls, op_code: OpCode, custom_message: Optional[str] = None) -> "Feedback":
        return cls(opCode=op_code.value, message=custom_message or get_message(op_code))


@dataclass
class Envelope:
    """Standard API response envelope: {data, feedback}."""
    data: Any
    feedback: Feedback

    def to_dict(self) -> dict:
        return {"data": self.data, "feedback": asdict(self.feedback)}


def success(data: Any = None, op_code: OpCode = OpCode.OK, message: Optional[str] = None) -> Envelope:
    """Create a successful response envelope."""
    return Envelope(data=data, feedback=Feedback.from_opcode(op_code, message))


def error(op_code: OpCode, message: Optional[str] = None, data: Any = None) -> Envelope:
    """Create an error response envelope."""
    return Envelope(data=data, feedback=Feedback.from_opcode(op_code, message))
