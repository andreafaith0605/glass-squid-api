"""Tests for organization list paging and batch-write limits."""
from api.utils.batch import MAX_BATCH_SIZE, validate_batch_size
from api.utils.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from api.utils.opcodes import OpCode


def test_organization_list_uses_default_page_size(client, web_proxy_headers):
    response = client.get("/api/organizations", headers={**web_proxy_headers, "Authorization": "Bearer test-token"})
    assert response.status_code == 200
    assert response.get_json()["data"]["pagination"] == {"page": 1, "pageSize": DEFAULT_PAGE_SIZE, "count": 0}


def test_organization_list_accepts_bounded_paging(client, web_proxy_headers):
    response = client.get("/api/organizations?page=3&page_size=25", headers={**web_proxy_headers, "Authorization": "Bearer test-token"})
    assert response.status_code == 200
    assert response.get_json()["data"]["pagination"]["page"] == 3
    assert response.get_json()["data"]["pagination"]["pageSize"] == 25


def test_organization_list_rejects_page_size_over_maximum(client, web_proxy_headers):
    response = client.get(f"/api/organizations?page_size={MAX_PAGE_SIZE + 1}", headers={**web_proxy_headers, "Authorization": "Bearer test-token"})
    assert response.status_code == 400
    assert response.get_json()["feedback"]["opCode"] == OpCode.BAD_REQUEST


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
