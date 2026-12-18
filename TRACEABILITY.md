# API traceability audit

**Purpose:** Map current Flask handlers and contracts to finalized business requirements, schema, authorization behavior, tests, and missing endpoints.

**Confidence note:** Reviewed API e87082d and specs cfd18b4 on 2026-12-13. Tests were inspected, not run; Supabase is not connected. No deployed service or live database was inspected. Requirement IDs link to the master matrix in specs.

**Current working-tree addendum (2026-12-18, Milestone 3 local verification):** `POST /api/auth/session`, `GET /api/auth/me`, and live membership-scoped `GET /api/organizations` are implemented across `app.py`, `api/services/supabase_token_verifier.py`, `api/services/user_access.py`, `api/services/auth_session.py`, `api/services/organization_access.py`, `api/services/organizations.py`, and `api/services/proxy_auth.py`. `pytest -v` ran and passed **88/88 tests** (using mocked Supabase clients), including `tests/test_auth_session.py`. `POST /api/organizations` remains a stub behind static bearer auth (`api/services/auth.py`). No live hosted Supabase or Vercel deployment was exercised.

Master requirement matrix: https://github.com/andreafaith0605/glass-squid-specs/blob/main/Development/TRACEABILITY.md

## Route-to-requirement and contract map

| Route/function | Related requirements | Request/data contract | Access behavior | Current implementation/tests |
|---|---|---|---|---|
| GET / | None; service metadata | JSON name/version/health/docs keys | Public | Implemented in app.py; no dedicated contract test noted. |
| GET /api/health | Operational only | Health response | Public | api/services/health.py; tests/test_health.py. Supabase-backed connectivity depends on configuration. |
| POST /api/auth/session | R01, R22, R24 | Empty body; returns `data.access.state` (`available` / `pending_membership`) | Supabase bearer token (direct or valid web proxy pair) + confirmed email | `api/services/auth_session.py` calls `gs_sign_up_account` RPC and membership check; `tests/test_auth_session.py` verifies confirmed-email, body rejection, proxy checks, archive/conflict redaction, and outage fail-closed behavior with mocks. |
| GET /api/auth/me | R01, R22, R24 | Empty body; returns `data.access.state` (`available` / `pending_membership`) | Supabase bearer token + linked non-archived account (direct or valid web proxy pair) | `api/services/auth_session.py` (`@linked_account_required`) reads account/membership without writing; `tests/test_auth_session.py` covers `404` unlinked, `403` archived, and `200` access state. |
| GET /api/organizations | R02, R24 | `page`/`page_size` (1–100); envelope with deduplicated sorted organizations and pagination | Supabase bearer token + linked non-archived account (direct or valid web proxy pair) | `api/services/organizations.py` + `api/services/organization_access.py` query active non-archived memberships/organizations in batches; `tests/test_auth_session.py` verifies paging, deduplication, sorting, archive exclusion, and batch failure fail-closed behavior. |
| POST /api/organizations | R03, R21 | JSON object or list of up to 25; Idempotency-Key required; envelope | Requires proxy keys, static bearer token, and idempotency header | Validates body shape/size and returns placeholder UUIDs; does not create database rows. Tests cover batch bounds and idempotency middleware only. |
| Other required product operations | R03–R21 (except org list), see master matrix | No implemented HTTP contract | No route/access check exists | Missing: admin/membership management, categories, financial transactions, receipts/signed URLs, dashboard, transaction search/detail, history, CSV, fine types/lifecycle, fine privacy projections. |

## Middleware, data contracts, and code locations

| Concern | Implementation location | Observed behavior | Required follow-up |
|---|---|---|---|
| Response envelope | api/utils/envelope.py; api/utils/opcodes.py | Common data and feedback/opCode/message shape. | Freeze it in endpoint contracts, including validation and auth failures. |
| Authentication | `api/services/supabase_token_verifier.py`, `api/services/user_access.py`, `api/services/auth_session.py`; legacy `api/services/auth.py` | User endpoints verify Supabase JWTs via `get_user(jwt)`, check `email_confirmed_at` on `POST /api/auth/session`, reject request bodies, resolve via `gs_sign_up_account` RPC or look up linked `account` rows, and emit `X-Request-ID` + `Cache-Control: no-store`. Legacy `api/services/auth.py` remains only on `POST /api/organizations`. | Replace legacy static bearer on `POST /api/organizations` and future write endpoints with Supabase user/admin auth + transactional actor context. |
| Proxy guard | `api/services/proxy_auth.py` | `web_proxy_allowed(allow_direct=True)` allows direct Android user calls without proxy headers while rejecting partial/invalid proxy header pairs; `require_web_proxy` still enforces both proxy keys on `POST /api/organizations`. | Keep shared proxy keys strictly as transport guards, never as user identity or role authorization. |
| Org operations | `api/services/organizations.py`, `api/services/organization_access.py` | `GET /api/organizations` queries active non-archived memberships/organizations for the linked account; `POST /api/organizations` remains a placeholder. | Implement real transactional write layer and admin/role authorization for `POST /api/organizations` and future modules. |
| Supabase wrapper | api/services/supabase.py | Rejects publishable/non-service keys for server use; client is lazy. set_actor is a no-op. | Implement safe transaction/RPC access and actor attribution. Never log or echo secret keys. |
| Idempotency | api/services/idempotency_middleware.py; api/utils/idempotency.py | In-memory claim/result/replay; key scoped by actor, method, path. | Production-safe shared persistence or transactional deduplication; bind key to verified actor and request fingerprint. |
| Pagination/batch | api/utils/pagination.py; api/utils/batch.py | Page size capped at 100; batch size capped at 25. | Specify these limits in the public contract and test boundaries after database queries exist. |

## Requirement coverage

| Requirement group | Routes/data implementation | Security and test status |
|---|---|---|
| R01, R22, R23: authentication and account linking | `POST /api/auth/session` and `GET /api/auth/me` implemented via `supabase_token_verifier.py`, `user_access.py`, and `auth_session.py`. School-domain restriction deferred per `v1.0.2.sql`. | `tests/test_auth_session.py` + `tests/test_supabase_token_verifier.py` pass with mocked Supabase Auth/RPC; SQL `v1.0.3.sql` + `Testing/account-resolution.sql` passed on disposable PostgreSQL 17.12. Live hosted integration remains pending deployment approval. |
| R02, R03, R21, R24: organizations and roles | `GET /api/organizations` implemented with active membership/archive filtering (`organization_access.py`); `POST /api/organizations` remains a stub; no admin/membership write routes. | `tests/test_auth_session.py` verifies membership scoping, archive exclusion, pagination, and empty state (`R02`/`R24`) with mocks; `POST /api/organizations` tests still cover batch/idempotency stubs only. |
| R04–R08, R10–R13: categories, transactions, dashboard, receipts, history, export | No corresponding routes or data handlers. | No role policy, tenant filtering, receipt access, fine redaction, or domain tests. |
| R14–R20: fine lifecycle and privacy | No fine routes or handlers. Schema views/triggers are specification artifacts only. | No actor/owner privacy checks or state-transition tests. |

## Schema and transaction risks

- Schema v1.0.0 uses no physical foreign keys by design. Financial trigger checks exist in SQL, while other logical-reference validation is assigned to Flask. Until that server logic exists, the database/API boundary is incomplete.
- SQL requires transaction-local glass_squid.actor_uuid for actor attribution and authorization. PostgREST calls cannot share transaction-local settings; migration v1.0.1 offers a bounded organization-only RPC. Current SupabaseService.set_actor is empty and no route calls the RPC.
- A transaction, private payee/source row, and any required receipt metadata need one atomic write. No corresponding handler or transaction wrapper exists.
- RLS is enabled without client policies and service-role access bypasses it. This makes API authorization and response shaping mandatory; current handlers have no database reads/writes for business data.
- Schema/migration application state, bucket provisioning, Supabase Auth settings, school-domain settings, and recovery procedures are unknown from local source.

## Test inventory and what it proves

| Test files | Current coverage | Not established |
|---|---|---|
| tests/test_auth.py | Missing, malformed, invalid static bearer; configured static bearer; direct web-only route blocked. | Supabase JWT validation, Google verified email, account linking, actor derivation, role or membership checks. |
| tests/test_organizations.py | Pagination defaults/bounds and batch size. | Real persistence, actor authorization, data isolation, archive, atomic RPC. |
| tests/test_idempotency_new.py, test_idempotency_actor_scope.py | In-process replay, concurrent claim behavior, actor scoping. | Multi-instance durability, request-body mismatch, database atomicity, serverless restart behavior. |
| tests/test_supabase.py | Server-key type acceptance and public-key rejection. | Secret storage, live DB permissions, transaction context, migrations. |
| `tests/test_auth_session.py` | Direct & proxied `POST /api/auth/session`, `GET /api/auth/me`, and `GET /api/organizations`: confirmed email, body rejection, proxy header validation, archive/conflict redaction, unlinked 404, deduplication/sorting/pagination, and batch/outage fail-closed behavior (`pytest -v`: 88/88 total suite passed on 2026-12-18). | Live hosted Supabase Auth/DB execution and multi-user write isolation against hosted Postgres. |
| `tests/test_supabase_token_verifier.py` | Mocks Supabase Auth `get_user(jwt)` for successful normalized identity, malformed/missing tokens, Auth 401/403, 5xx/429, network timeout, and unexpected exceptions. | Live Supabase Auth call against a hosted project. |
| tests/test_cors.py, test_envelope.py, test_health.py | Middleware/envelope/health behavior. | Product authorization and all R01–R24 domain rules. |

## Environment and deployment trace

| Name | Source | Current documentation | Notes |
|---|---|---|---|
| SUPABASE_URL | api/utils/config.py | .env.example, CLAUDE.md | Project URL; no live endpoint was checked. |
| SUPABASE_KEY | api/utils/config.py | .env.example, CLAUDE.md | Server service/secret key; must remain server-side. |
| CORS_ORIGINS | api/utils/config.py | .env.example, CLAUDE.md | Comma-separated origin list. |
| BEARER_TOKEN | api/utils/config.py | .env.example, CLAUDE.md | Stub-only auth value; remove/replace before production identity. |
| GLASS_SQUID_API_PROXY_KEY | api/utils/config.py | .env.example, CLAUDE.md | Shared secret required from the web proxy. |
| GLASS_SQUID_WEB_PROXY_KEY | api/utils/config.py | .env.example, CLAUDE.md | Separate shared web proxy secret. |
| IDEMPOTENCY_TTL | api/utils/config.py | .env.example, CLAUDE.md | Seconds for in-memory records. |
| PORT | app.py | .env.example, CLAUDE.md | Local server port. |

No API environment variable above is undocumented in the checked-in API example/guide. The web repo separately reads APP_URL and CONTACT_EMAIL without listing them in its .env.example; Android Gradle expects SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in local.properties without a checked-in example.

## Measurable API acceptance gates for Android work

1. Every Android-facing endpoint has a contract ID, request/response schema, error mapping, role matrix, org scope, and matching API integration test before a client screen depends on it.
2. Authentication tests accept a valid verified, linked school Google/Supabase identity and reject invalid signature, wrong provider/domain, unlinked account, disabled account, expired token, and caller-supplied actor/admin fields.
3. For two organizations and all three roles, every read/write test proves both allowed and denied cases at the API boundary, including direct calls that bypass the web proxy.
4. Replaying one verified actor’s idempotency key and identical operation returns the same result without duplicate writes; a different actor cannot replay it. The result remains correct across process restart or multiple instances.
5. Transaction plus private data plus receipt metadata is atomic. Failure at each step leaves no partial financial record and no dangling receipt metadata.
6. Fine tests cover full-amount-only payment, required digital proof/reference, second-officer review, rejection/void returning unpaid, waiver reason, no self-waiver, and privacy projections for officer, subject, and unrelated member.
7. Integration evidence records exact API/schema revisions and demonstrates that no SQL migration is run without approval.

