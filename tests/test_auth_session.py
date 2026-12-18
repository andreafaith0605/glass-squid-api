"""Exercise Supabase-authenticated Flask routes with fake HTTP responses."""
import base64
from collections import defaultdict, deque
import json
from uuid import UUID

import httpx
import pytest


AUTH_TOKEN = "test.access.token"
AUTH_UUID = "10000000-0000-0000-0000-000000000001"
ACCOUNT_UUID = "20000000-0000-0000-0000-000000000001"
ARCHIVED_ORG = "30000000-0000-0000-0000-000000000001"
ACTIVE_ORG = "30000000-0000-0000-0000-000000000002"
CONFIRMED_AT = "2026-01-01T00:00:00Z"
BEARER_HEADERS = {"Authorization": f"Bearer {AUTH_TOKEN}"}
AUTH = "/auth/v1/user"
RPC = "/rest/v1/rpc/gs_sign_up_account"
ACCOUNT = "/rest/v1/account"
MEMBERSHIP = "/rest/v1/membership"
ORGANIZATION = "/rest/v1/organization"
RPC_ROW = [{"account_uuid": ACCOUNT_UUID, "is_admin": True, "was_created": False}]


@pytest.fixture
def upstream(monkeypatch):
    payload = base64.urlsafe_b64encode(b'{"role":"service_role"}').decode().rstrip("=")
    fake_key = f"header.{payload}.signature"
    monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", fake_key)
    monkeypatch.setenv("GLASS_SQUID_API_PROXY_KEY", "test-api-proxy-key")
    monkeypatch.setenv("GLASS_SQUID_WEB_PROXY_KEY", "test-web-proxy-key")
    replies = defaultdict(deque)
    requests = []

    def send(_client, outgoing, **_options):
        requests.append(outgoing)
        assert outgoing.url.host == "test.supabase.co"
        assert outgoing.headers["apikey"] == fake_key
        token = AUTH_TOKEN if outgoing.url.path == AUTH else fake_key
        assert outgoing.headers["Authorization"] == f"Bearer {token}"
        reply = replies[outgoing.url.path].popleft()
        if isinstance(reply, Exception):
            raise reply
        status, data = reply
        return httpx.Response(status, json=data, request=outgoing)

    monkeypatch.setattr(httpx.Client, "send", send)
    return replies, requests


def trusted_user(email="  MEMBER@example.test ", email_confirmed_at=CONFIRMED_AT):
    return {
        "id": AUTH_UUID, "email": email, "email_confirmed_at": email_confirmed_at,
        "confirmed_at": CONFIRMED_AT, "created_at": CONFIRMED_AT, "aud": "authenticated",
        "app_metadata": {}, "user_metadata": {"name": "Untrusted name", "is_admin": True},
    }


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json["data"] is None
    assert response.json["feedback"]["opCode"] == code


def test_direct_session_normalizes_trusted_identity_and_redacts_response(client, upstream):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[RPC].append((200, RPC_ROW))
    replies[MEMBERSHIP].append((200, []))
    request_id = "40000000-0000-0000-0000-000000000001"
    response = client.post("/api/auth/session", headers={
        **BEARER_HEADERS, "X-Request-ID": request_id, "X-User-ID": "untrusted",
    })

    assert response.status_code == 200
    assert response.json == {
        "data": {"access": {"state": "pending_membership"}},
        "feedback": {"opCode": "OK", "message": "Account successfully resolved."},
    }
    assert response.headers["X-Request-ID"] == request_id
    assert response.headers["Cache-Control"] == "no-store"
    assert [outgoing.url.path for outgoing in requests] == [AUTH, RPC, MEMBERSHIP]
    assert json.loads(requests[1].content) == {
        "p_auth_user_uuid": AUTH_UUID, "p_verified_email": "member@example.test", "p_display_name": None,
    }
    assert requests[2].url.params["account_uuid"] == f"eq.{ACCOUNT_UUID}"


def test_proxied_session_checks_later_memberships_and_excludes_archived_organizations(
    client, upstream, web_proxy_headers,
):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[RPC].append((200, RPC_ROW))
    replies[MEMBERSHIP].extend([
        (200, [{"id": 50, "organization_uuid": ARCHIVED_ORG}]),
        (200, [{"id": 53, "organization_uuid": ACTIVE_ORG}]),
    ])
    replies[ORGANIZATION].extend([(200, []), (200, [{"uuid": ACTIVE_ORG, "name": "Active"}])])

    response = client.post("/api/auth/session", headers={**web_proxy_headers, **BEARER_HEADERS})

    assert response.status_code == 200
    assert response.json["data"] == {"access": {"state": "available"}}
    _, _, first_page, first_org, second_page, second_org = requests
    assert second_page.url.params["id"] == "gt.50"
    for page in (first_page, second_page):
        assert page.url.params["account_uuid"] == f"eq.{ACCOUNT_UUID}"
        assert page.url.params["is_active"].lower() == "eq.true"
        assert page.url.params["archived_at"] == "is.null"
    for outgoing, uuid in ((first_org, ARCHIVED_ORG), (second_org, ACTIVE_ORG)):
        assert outgoing.url.params["uuid"] == f"in.({uuid})"
        assert outgoing.url.params["archived_at"] == "is.null"


@pytest.mark.parametrize("headers, status, code", [
    ({}, 401, "UNAUTHORIZED"),
    ({"Authorization": "Bearer"}, 401, "UNAUTHORIZED"),
    ({"Authorization": "Basic abc"}, 401, "UNAUTHORIZED"),
    ({"Authorization": "Bearer one, Bearer two"}, 401, "UNAUTHORIZED"),
    ({**BEARER_HEADERS, "X-Glass-Squid-Api-Proxy-Key": ""}, 403, "FORBIDDEN"),
    ({**BEARER_HEADERS, "X-Glass-Squid-Api-Proxy-Key": "test-api-proxy-key"}, 403, "FORBIDDEN"),
])
def test_rejects_malformed_credentials_before_upstream(client, upstream, headers, status, code):
    _, requests = upstream
    response = client.post("/api/auth/session", headers={**headers, "X-Request-ID": "invalid"})
    assert_error(response, status, code)
    assert UUID(response.headers["X-Request-ID"]).version == 4
    assert not requests


def test_proxy_credentials_alone_do_not_authenticate_user(client, upstream, web_proxy_headers):
    assert_error(client.post("/api/auth/session", headers=web_proxy_headers), 401, "UNAUTHORIZED")
    assert not upstream[1]


def test_wrong_proxy_pair_is_rejected_before_auth(client, upstream, web_proxy_headers):
    response = client.post("/api/auth/session", headers={
        **BEARER_HEADERS, **web_proxy_headers, "X-Glass-Squid-Web-Proxy-Key": "wrong",
    })
    assert_error(response, 403, "FORBIDDEN")
    assert not upstream[1]


def test_rejects_client_supplied_identity_body(client, upstream):
    response = client.post("/api/auth/session", headers=BEARER_HEADERS, json={"email": "client@example.test"})
    assert_error(response, 400, "BAD_REQUEST")
    assert not upstream[1]


@pytest.mark.parametrize("email, confirmation", [
    (None, CONFIRMED_AT), ("bad-email", CONFIRMED_AT), ("member@example.test", None),
])
def test_requires_confirmed_email_before_rpc(client, upstream, email, confirmation):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user(email, confirmation)))
    assert_error(client.post("/api/auth/session", headers=BEARER_HEADERS), 403, "FORBIDDEN")
    assert [outgoing.url.path for outgoing in requests] == [AUTH]


@pytest.mark.parametrize("reply, status, code", [
    ((401, {"msg": "expired", "error_code": "bad_jwt"}), 401, "UNAUTHORIZED"),
    ((401, {"message": "Invalid API key"}), 500, "INTERNAL_ERROR"),
    ((403, {"msg": "feature is unavailable"}), 500, "INTERNAL_ERROR"),
    ((429, {"msg": "rate limit"}), 503, "INTERNAL_ERROR"),
    ((503, {"msg": "unavailable"}), 503, "INTERNAL_ERROR"),
    ((200, {"id": AUTH_UUID}), 500, "INTERNAL_ERROR"),
    (httpx.ReadTimeout("timeout"), 503, "INTERNAL_ERROR"),
])
def test_auth_errors_never_call_the_resolver(client, upstream, reply, status, code):
    replies, requests = upstream
    replies[AUTH].append(reply)
    assert_error(client.post("/api/auth/session", headers=BEARER_HEADERS), status, code)
    assert [outgoing.url.path for outgoing in requests] == [AUTH]


@pytest.mark.parametrize("sqlstate, message, status, code", [
    ("42501", "This account is archived", 403, "FORBIDDEN"),
    ("42501", "permission denied for function", 500, "INTERNAL_ERROR"),
    ("23505", "This email belongs to a different account", 409, "CONFLICT"),
    ("23505", "This email matches multiple accounts", 409, "CONFLICT"),
    ("23505", "This email is linked to a different Auth user", 409, "CONFLICT"),
    ("PGRST003", "database pool timeout", 503, "INTERNAL_ERROR"),
])
def test_resolver_errors_are_redacted_and_skip_membership(client, upstream, caplog, sqlstate, message, status, code):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[RPC].append((400, {"code": sqlstate, "message": message, "details": "private-db-data"}))
    response = client.post("/api/auth/session", headers=BEARER_HEADERS)
    assert_error(response, status, code)
    assert [outgoing.url.path for outgoing in requests] == [AUTH, RPC]
    assert "private-db-data" not in response.get_data(as_text=True) + caplog.text
    assert AUTH_TOKEN not in caplog.text


def test_membership_outage_is_not_treated_as_no_membership(client, upstream):
    replies, _ = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[RPC].append((200, RPC_ROW))
    replies[MEMBERSHIP].append(httpx.ConnectError("private connection detail"))
    assert_error(client.post("/api/auth/session", headers=BEARER_HEADERS), 503, "INTERNAL_ERROR")


def test_missing_resolver_result_does_not_grant_access(client, upstream):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[RPC].append((200, []))
    assert_error(client.post("/api/auth/session", headers=BEARER_HEADERS), 500, "INTERNAL_ERROR")
    assert [outgoing.url.path for outgoing in requests] == [AUTH, RPC]


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/organizations"])
@pytest.mark.parametrize("account_rows, status, code", [
    ([], 404, "NOT_FOUND"),
    ([{"uuid": ACCOUNT_UUID, "archived_at": CONFIRMED_AT}], 403, "FORBIDDEN"),
])
def test_reads_reject_unlinked_and_archived_users_without_writes(
    client, upstream, path, account_rows, status, code,
):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user(email=None, email_confirmed_at=None)))
    replies[ACCOUNT].append((200, account_rows))

    assert_error(client.get(path, headers=BEARER_HEADERS), status, code)
    assert [(outgoing.method, outgoing.url.path) for outgoing in requests] == [
        ("GET", AUTH), ("GET", ACCOUNT),
    ]
    assert requests[1].url.params["auth_user_uuid"] == f"eq.{AUTH_UUID}"
    assert set(requests[1].url.params) == {"select", "auth_user_uuid", "limit"}


def test_me_reads_linked_account_without_requiring_confirmed_email(client, upstream):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user(email=None, email_confirmed_at=None)))
    replies[ACCOUNT].append((200, [{"uuid": ACCOUNT_UUID, "archived_at": None}]))
    replies[MEMBERSHIP].append((200, [{"id": 1, "organization_uuid": ACTIVE_ORG}]))
    replies[ORGANIZATION].append((200, [{"uuid": ACTIVE_ORG, "name": "Active"}]))

    response = client.get("/api/auth/me?auth_user_uuid=untrusted", headers=BEARER_HEADERS)

    assert response.status_code == 200
    assert response.json == {
        "data": {"access": {"state": "available"}},
        "feedback": {"opCode": "OK", "message": "Account information retrieved."},
    }
    assert [outgoing.url.path for outgoing in requests] == [AUTH, ACCOUNT, MEMBERSHIP, ORGANIZATION]
    assert requests[1].url.params["auth_user_uuid"] == f"eq.{AUTH_UUID}"
    assert requests[2].url.params["account_uuid"] == f"eq.{ACCOUNT_UUID}"


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/organizations"])
def test_reads_reject_missing_bearer_and_partial_proxy(client, upstream, path):
    assert_error(client.get(path), 401, "UNAUTHORIZED")
    assert_error(client.get(path, headers={
        **BEARER_HEADERS, "X-Glass-Squid-Api-Proxy-Key": "test-api-proxy-key",
    }), 403, "FORBIDDEN")
    assert not upstream[1]


def test_organization_list_uses_default_page_size_and_handles_no_memberships(client, upstream, web_proxy_headers):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[ACCOUNT].append((200, [{"uuid": ACCOUNT_UUID, "archived_at": None}]))
    replies[MEMBERSHIP].append((200, []))

    response = client.get("/api/organizations", headers={**BEARER_HEADERS, **web_proxy_headers})

    assert response.status_code == 200
    assert response.json["data"] == {"organizations": [], "pagination": {"page": 1, "pageSize": 50, "count": 0}}
    assert [outgoing.url.path for outgoing in requests] == [AUTH, ACCOUNT, MEMBERSHIP]


@pytest.mark.parametrize("query", ["page=no", "page=0", "page_size=101", "page_size=0"])
def test_organization_list_rejects_invalid_pagination(client, upstream, query):
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[ACCOUNT].append((200, [{"uuid": ACCOUNT_UUID, "archived_at": None}]))

    assert_error(client.get(f"/api/organizations?{query}", headers=BEARER_HEADERS), 400, "BAD_REQUEST")
    assert [outgoing.url.path for outgoing in requests] == [AUTH, ACCOUNT]


@pytest.mark.parametrize("page, visible", [
    (1, [{"uuid": "30000000-0000-0000-0000-000000000003", "name": "Alpha"},
         {"uuid": "30000000-0000-0000-0000-000000000004", "name": "Alpha"}]),
    (2, [{"uuid": ACTIVE_ORG, "name": "Zeta"}]),
    (3, []),
])
def test_organization_list_deduplicates_sorts_and_counts_the_current_page(client, upstream, page, visible):
    lower_uuid = "30000000-0000-0000-0000-000000000003"
    higher_uuid = "30000000-0000-0000-0000-000000000004"
    replies, requests = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[ACCOUNT].append((200, [{"uuid": ACCOUNT_UUID, "archived_at": None}]))
    replies[MEMBERSHIP].extend([
        (200, [{"id": 1, "organization_uuid": ACTIVE_ORG}, {"id": 2, "organization_uuid": higher_uuid},
               {"id": 3, "organization_uuid": ARCHIVED_ORG}]),
        (200, [{"id": 4, "organization_uuid": lower_uuid}, {"id": 5, "organization_uuid": ACTIVE_ORG}]),
        (200, []),
    ])
    replies[ORGANIZATION].extend([
        (200, [{"uuid": higher_uuid, "name": "Alpha"}]),
        (200, [{"uuid": ACTIVE_ORG, "name": "Zeta"}]),
        (200, []),
        (200, [{"uuid": lower_uuid, "name": "Alpha", "description": "not part of the response"},
               {"uuid": ACTIVE_ORG, "name": "Zeta"}]),
    ])

    response = client.get(f"/api/organizations?page={page}&page_size=2", headers=BEARER_HEADERS)

    assert response.status_code == 200
    assert response.json["data"] == {
        "organizations": visible, "pagination": {"page": page, "pageSize": 2, "count": len(visible)},
    }
    queries = [outgoing.url.params for outgoing in requests if outgoing.url.path == ORGANIZATION]
    assert all(query["archived_at"] == "is.null" for query in queries)
    assert queries[1]["uuid"] == f"in.({ARCHIVED_ORG},{ACTIVE_ORG})"


def test_organization_list_fails_closed_if_a_later_membership_batch_fails(client, upstream):
    replies, _ = upstream
    replies[AUTH].append((200, trusted_user()))
    replies[ACCOUNT].append((200, [{"uuid": ACCOUNT_UUID, "archived_at": None}]))
    replies[MEMBERSHIP].extend([
        (200, [{"id": 1, "organization_uuid": ACTIVE_ORG}]),
        httpx.ReadTimeout("private connection detail"),
    ])
    replies[ORGANIZATION].append((200, [{"uuid": ACTIVE_ORG, "name": "Active"}]))

    assert_error(client.get("/api/organizations", headers=BEARER_HEADERS), 503, "INTERNAL_ERROR")
