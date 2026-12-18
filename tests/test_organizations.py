"""Tests for organization batch-write limits."""
from api.utils.batch import MAX_BATCH_SIZE, validate_batch_size


def test_batch_write_limit_is_explicit():
    assert validate_batch_size([{}] * MAX_BATCH_SIZE) is None
    assert "at most" in validate_batch_size([{}] * (MAX_BATCH_SIZE + 1))


def test_organization_batch_write_rejects_over_limit(client, web_proxy_headers):
    response = client.post(
        "/api/organizations",
        headers={**web_proxy_headers,
            "Authorization": "Bearer test-token",
            "Idempotency-Key": "too-many-organizations",
        },
        json=[{}] * (MAX_BATCH_SIZE + 1),
    )
    assert response.status_code == 400
    assert "at most" in response.get_json()["feedback"]["message"]
