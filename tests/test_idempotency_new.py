"""Tests for idempotency middleware."""
import threading
from flask import Flask
from api.services.idempotency_middleware import idempotent
from api.utils.opcodes import OpCode


def test_missing_idempotency_key(client, web_proxy_headers):
    response = client.post("/api/organizations", headers={**web_proxy_headers, "Authorization": "Bearer test-token"}, json={"name": "Test Org"})
    assert response.status_code == 400
    assert response.get_json()["feedback"]["opCode"] == OpCode.BAD_REQUEST


def test_replay_returns_stored_response_without_reexecuting_write():
    app = Flask(__name__)
    write_count = 0

    @idempotent
    def write():
        nonlocal write_count
        write_count += 1
        return {"data": {"write": write_count}, "feedback": {"opCode": "CREATED", "message": "Resource created"}}, 201

    headers = {"Idempotency-Key": "key-123"}
    with app.test_request_context("/write", method="POST", headers=headers):
        first = write()
    with app.test_request_context("/write", method="POST", headers=headers):
        second = write()
    assert write_count == 1
    assert first[0]["feedback"]["opCode"] == "CREATED"
    assert second[0]["data"] == {"write": 1}
    assert second[0]["feedback"]["opCode"] == OpCode.IDEMPOTENT_REPLAY


def test_simultaneous_requests_execute_write_once():
    app = Flask(__name__)
    write_started, allow_finish = threading.Event(), threading.Event()
    write_count, results = 0, []

    @idempotent
    def write():
        nonlocal write_count
        write_count += 1
        write_started.set()
        allow_finish.wait(timeout=2)
        return {"data": {"write": write_count}, "feedback": {"opCode": "CREATED", "message": "Resource created"}}, 201

    def request_write():
        with app.test_request_context("/write", method="POST", headers={"Idempotency-Key": "same-key"}):
            results.append(write())

    first, second = threading.Thread(target=request_write), threading.Thread(target=request_write)
    first.start()
    assert write_started.wait(timeout=1)
    second.start()
    allow_finish.set()
    first.join(timeout=2)
    second.join(timeout=2)
    assert not first.is_alive() and not second.is_alive()
    assert write_count == 1
    assert sorted(result[0]["feedback"]["opCode"] for result in results) == ["CREATED", "IDEMPOTENT_REPLAY"]
