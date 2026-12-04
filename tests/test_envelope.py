"""Tests for response envelope utilities."""
import pytest
from api.utils.envelope import success, error, Envelope, Feedback
from api.utils.opcodes import OpCode


class TestEnvelope:
    """Tests for response envelope."""

    def test_success_envelope(self):
        """Success creates proper envelope."""
        env = success(data={"id": 1}, op_code=OpCode.CREATED)
        assert env.data == {"id": 1}
        assert env.feedback.opCode == OpCode.CREATED
        assert env.feedback.message == "Resource created"

    def test_success_custom_message(self):
        """Success accepts custom message."""
        env = success(data={}, op_code=OpCode.OK, message="Custom message")
        assert env.feedback.message == "Custom message"

    def test_error_envelope(self):
        """Error creates proper envelope."""
        env = error(OpCode.NOT_FOUND, "Resource missing", data={"resource": "org"})
        assert env.data == {"resource": "org"}
        assert env.feedback.opCode == OpCode.NOT_FOUND
        assert env.feedback.message == "Resource missing"

    def test_envelope_to_dict(self):
        """Envelope serializes to dict correctly."""
        env = success(data={"key": "value"}, op_code=OpCode.OK)
        d = env.to_dict()
        assert d == {
            "data": {"key": "value"},
            "feedback": {"opCode": "OK", "message": "Request successful"}
        }

    def test_feedback_from_opcode(self):
        """Feedback.from_opcode creates correct feedback."""
        fb = Feedback.from_opcode(OpCode.FORBIDDEN)
        assert fb.opCode == "FORBIDDEN"
        assert fb.message == "Access denied"
