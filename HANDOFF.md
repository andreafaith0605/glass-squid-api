# API handoff

**Purpose:** Orient the next engineer to Flask routes, middleware, Supabase boundary, tests, configuration, and the gap between current stubs and the specified product.

**Confidence note:** Reviewed against API e87082d and specs cfd18b4 on 2026-12-13. Source, tests, and local deployment configuration were inspected but not run. No live database or Vercel deployment was inspected.

**Current status update (2026-12-18, Milestone 3 local verification):** `POST /api/auth/session`, `GET /api/auth/me`, and live membership-scoped `GET /api/organizations` are now implemented via `api/services/supabase_token_verifier.py`, `api/services/user_access.py`, `api/services/auth_session.py`, `api/services/organization_access.py`, and `api/services/organizations.py`, with optional direct access and strict proxy-pair validation in `api/services/proxy_auth.py`. `pytest -v` passes **88/88** locally (using mocked Supabase clients). `POST /api/organizations` remains a placeholder stub behind static bearer auth (`api/services/auth.py`). Live Supabase / Vercel deployment was not exercised.

## Runtime structure

| Concern | Location |
|---|---|
| Flask app, route registration, generic exception response | app.py |
| Supabase JWT verification | api/services/supabase_token_verifier.py |
| User auth & linked-account decorators (`X-Request-ID`, `Cache-Control: no-store`) | api/services/user_access.py |
| Account resolution & current-account access endpoints | api/services/auth_session.py |
| Membership-scoped organization queries | api/services/organization_access.py |
| Bearer-token stub (used only by `POST /api/organizations`) | api/services/auth.py |
| Web proxy header validation (`web_proxy_allowed`, `require_web_proxy`) | api/services/proxy_auth.py |
| Organization list (live) and create (placeholder) | api/services/organizations.py |
| Supabase client and server-key check | api/services/supabase.py |
| Idempotency middleware/store | api/services/idempotency_middleware.py and api/utils/idempotency.py |
| Pagination and batch limits | api/utils/pagination.py and api/utils/batch.py |
| Response envelope and opcode registry | api/utils/envelope.py and api/utils/opcodes.py |
| Configuration | api/utils/config.py and .env.example |
| Test fixtures and behavior tests (`88/88` passing) | tests/ |
| Vercel entry/build routing | vercel.json |
| Cross-repository requirements/contracts | https://github.com/andreafaith0605/glass-squid-specs/blob/main/Development/TRACEABILITY.md |

## Current routes and behavior

| Route | Access in current code | Current result |
|---|---|---|
| GET / | Public | API name/version and health/docs paths. |
| GET /api/health | Public | Health handler. |
| POST /api/auth/session | Supabase bearer token (direct or valid web proxy pair); rejects any request body | Verifies confirmed email from trusted Supabase Auth lookup, calls `gs_sign_up_account` RPC, maps archive/conflict errors safely, and returns `{"access": {"state": "available" \| "pending_membership"}}`. |
| GET /api/auth/me | Supabase bearer token + linked non-archived `account` row (direct or valid web proxy pair); rejects any request body | Returns `{"access": {"state": "available" \| "pending_membership"}}` without linking or creating an account (`404` if unlinked, `403` if archived). |
| GET /api/organizations | Supabase bearer token + linked non-archived `account` row (direct or valid web proxy pair); rejects any request body | Validates pagination (`page`, `page_size` 1–100) and returns deduplicated, sorted active non-archived organizations from `membership` + `organization` for the linked account. |
| POST /api/organizations | Web proxy headers, static bearer token, Idempotency-Key | Accepts one object or bounded batch (up to 25) and returns placeholder UUIDs. No database write. |

Organization and auth responses use a data/feedback envelope. User endpoints attach `X-Request-ID` and `Cache-Control: no-store` and reject malformed or partial web proxy header pairs while allowing direct Android calls without proxy headers.

There are still no implemented endpoints for real organization creation/admin actions, memberships management, categories, transactions, receipts/signed links, dashboard, history/audit projection, CSV export, fine types, fines, payments, verification, rejection, void, or waiver. Their intended data model is in the specs, not in live handlers.

## Important security and correctness gaps

1. `POST /api/organizations` still uses `api/services/auth.py` (static `BEARER_TOKEN` assigned as `actor_uuid`) and returns placeholder UUIDs without persisting to Supabase.
2. `SupabaseService.set_actor` is still a no-op; future write handlers must set transaction-local `glass_squid.actor_uuid` or use transactional RPCs.
3. Idempotency state is process-local. It cannot guarantee replay behavior across serverless instances/restarts and is currently scoped by the static token on `POST /api/organizations`.
4. Supabase service-role access bypasses RLS. Every endpoint must enforce organization/role scoping and redact DTOs server-side; `POST /api/auth/session`, `GET /api/auth/me`, and `GET /api/organizations` do this, while future endpoints must maintain the same boundary.
5. The schema intentionally lacks physical foreign keys and relies on triggers plus server validation for multi-row financial writes (not yet implemented).
6. API tests (`88/88` passing) mock Supabase Auth and PostgREST/RPC; hosted database migration (`v1.0.2.sql` / `v1.0.3.sql`) and live integration tests against a real hosted Supabase/Vercel deployment are not yet executed.

## Database contract and migration boundary

Specs provide a v1.0.0 schema/migration for account, setting, organization, membership, category, fine_type, fine, financial_transaction, transaction_private, receipt, audit_event, and derived views. Money is integer centavos; financial rows are preserved; fine state is derived; audit rows are append-only under application permissions.

Forward migration v1.0.1 is labeled review-only and adds gs_apply_sync_push for organization.create and organization.archive only. It is not a transaction wrapper for receipts or financial operations and its deployment status is unknown. Verify the live database and obtain approval before any migration or data change.

## Configuration and deployment

api/utils/config.py reads SUPABASE_URL, SUPABASE_KEY, CORS_ORIGINS, BEARER_TOKEN, GLASS_SQUID_API_PROXY_KEY, GLASS_SQUID_WEB_PROXY_KEY, IDEMPOTENCY_TTL, and PORT. These names are listed in .env.example and CLAUDE.md. Do not put values in documentation. SUPABASE_KEY must be a service-role/secret key server-side; BEARER_TOKEN is stub authentication, not a production credential model.

vercel.json routes the Flask app through @vercel/python. The repository does not show that a current deployment is linked to or running this revision. There is no checked-in CI or migration runner in the inspected file inventory.

## Handoff workflow

1. Read the finalized business requirements and master traceability audit before adding handlers.
2. Define endpoint contract, auth subject, tenant scope, role, validation, response projection, status/error codes, idempotency behavior, and tests before implementation.
3. Only after endpoint and account-resolution gates are approved, integrate the isolated verifier with the intended middleware/route. The verifier alone does not map a Supabase user to a Hayag account. Never accept actor UUID, email confirmation, or admin status from request JSON.
4. Keep each financial mutation and its dependent private data/evidence atomic under the database actor context.
5. Add integration tests for both allowed and denied access, using more than one organization and role. Mock-only unit tests do not prove tenant isolation.
6. Update TRACEABILITY.md when routes, schema, authorization, environment names, or tests change. Preserve worktree changes; inspect status before editing.

