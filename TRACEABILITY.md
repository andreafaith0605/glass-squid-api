# API traceability audit

**Purpose:** Map current Flask handlers and contracts to finalized business requirements, schema, authorization behavior, tests, and missing endpoints.

**Confidence note:** Reviewed API e87082d and specs cfd18b4 on 2026-12-13. Tests were inspected, not run; Supabase is not connected. No deployed service or live database was inspected. Requirement IDs link to the master matrix in specs.

**Current working-tree addendum (2026-12-18):** `api/services/supabase_token_verifier.py` and `tests/test_supabase_token_verifier.py` are present as untracked files. The verifier calls Supabase Auth `get_user(jwt)`, normalizes the returned user ID/email, and maps Auth/network/unexpected failures to sanitized status classes. Its tests use mocks. The verifier is isolated: it is not called by `api/services/auth.py` or any route. Account resolution, confirmed-email enforcement in a route, and organization authorization remain unimplemented. The baseline observations below should be read with this addendum and rechecked before implementation.

Master requirement matrix: https://github.com/andreafaith0605/glass-squid-specs/blob/main/Development/TRACEABILITY.md

## Route-to-requirement and contract map

| Route/function | Related requirements | Request/data contract | Access behavior | Current implementation/tests |
|---|---|---|---|---|
| GET / | None; service metadata | JSON name/version/health/docs keys | Public | Implemented in app.py; no dedicated contract test noted. |
| GET /api/health | Operational only | Health response | Public | api/services/health.py; tests/test_health.py. Supabase-backed connectivity depends on configuration. |
| GET /api/organizations | R02, indirectly R24 | page/page_size; envelope with organizations and pagination | Requires both proxy keys and static bearer token | Validates pagination then returns empty organizations; tests cover paging and access middleware, not persistence or membership. |
| POST /api/organizations | R03, R21 | JSON object or list of up to 25; Idempotency-Key required; envelope | Requires proxy keys, static bearer token, and idempotency header | Validates body shape/size and returns placeholder UUIDs; does not create database rows. Tests cover batch bounds and idempotency middleware only. |
| Other required product operations | R01–R24, see master matrix | No implemented HTTP contract | No route/access check exists | Missing: login/session/account link, memberships/admin, categories, financial transactions, receipts/signed URLs, dashboard, transaction search/detail, history, CSV, fine types/lifecycle, fine privacy projections. |

## Middleware, data contracts, and code locations

| Concern | Implementation location | Observed behavior | Required follow-up |
|---|---|---|---|
| Response envelope | api/utils/envelope.py; api/utils/opcodes.py | Common data and feedback/opCode/message shape. | Freeze it in endpoint contracts, including validation and auth failures. |
| Authentication | `api/services/auth.py`; isolated `api/services/supabase_token_verifier.py` | Middleware still compares a static bearer value and assigns it to `g.actor_uuid`. The new verifier calls Supabase Auth and returns user ID/email, but no middleware or route calls it. | Integrate only after an approved endpoint/account-resolution design. Enforce confirmed email using trusted Auth data; do not accept identity or privilege claims from request JSON. Resolve account and authorize membership separately. |
| Proxy guard | api/services/proxy_auth.py | Constant-time comparison for two shared proxy headers; guards web-only org routes. | Keep as an additional server-to-server gate, while independently authenticating user and authorizing each request. |
| Org operations | api/services/organizations.py | Empty list and fabricated create response. | Query/persist through a transactional data access layer; enforce admin/membership, archive semantics, and output fields. |
| Supabase wrapper | api/services/supabase.py | Rejects publishable/non-service keys for server use; client is lazy. set_actor is a no-op. | Implement safe transaction/RPC access and actor attribution. Never log or echo secret keys. |
| Idempotency | api/services/idempotency_middleware.py; api/utils/idempotency.py | In-memory claim/result/replay; key scoped by actor, method, path. | Production-safe shared persistence or transactional deduplication; bind key to verified actor and request fingerprint. |
| Pagination/batch | api/utils/pagination.py; api/utils/batch.py | Page size capped at 100; batch size capped at 25. | Specify these limits in the public contract and test boundaries after database queries exist. |

## Requirement coverage

| Requirement group | Routes/data implementation | Security and test status |
|---|---|---|
| R01, R22, R23: authentication and account linking | No session/account-linking endpoint. Static bearer middleware remains. An isolated Supabase Auth verifier exists but is not wired into middleware/routes. | Mock tests cover verifier success and sanitized failure classifications; they do not establish route integration, confirmed-email enforcement, account linking, or school-domain eligibility. Existing static-token tests cover only the old middleware. |
| R02, R03, R21, R24: organizations and roles | Organization route only; list/create stubs. No membership/admin routes. | Proxy shared-key check is present; no user/org/role authorization. Tests are stub tests. |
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
| `tests/test_supabase_token_verifier.py` | Mocks Supabase Auth `get_user(jwt)` for successful normalized identity, malformed/missing tokens, Auth 401/403, 5xx/429, network timeout, and unexpected exceptions. | No real Supabase call, route/middleware integration, confirmed-email policy, account resolution, or organization authorization. |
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

