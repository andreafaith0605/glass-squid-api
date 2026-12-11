from flask import Flask, g

from api.services.idempotency_middleware import idempotent


def test_idempotency_key_is_claimed_before_write_and_scoped_to_actor():
    app = Flask(__name__)
    writes: list[str] = []

    @idempotent
    def write():
        writes.append(g.actor_uuid)
        return {"data": {"actor": g.actor_uuid}, "feedback": {"opCode": "CREATED", "message": "Created"}}, 201

    for actor in ("actor-a", "actor-b", "actor-a"):
        with app.test_request_context("/write", method="POST", headers={"Idempotency-Key": "same-key"}):
            g.actor_uuid = actor
            write()

    assert writes == ["actor-a", "actor-b"]
