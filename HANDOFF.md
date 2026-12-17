# API handoff

**Purpose:** Orient the next engineer to Flask routes, middleware, Supabase boundary, tests, configuration, and the gap between current stubs and the specified product.

**Confidence note:** Reviewed against API e87082d and specs cfd18b4 on 2026-12-13. Source, tests, and local deployment configuration were inspected but not run. No live database or Vercel deployment was inspected.

**Current status update (2026-12-18):** `api/services/supabase_token_verifier.py` now contains an isolated Supabase Auth access-token verifier, with mock-based tests in `tests/test_supabase_token_verifier.py`. It is **not connected** to `api/services/auth.py`, any route, or account resolution. The route behavior described below is the previously inspected baseline; re-check implementation before relying on older observations. No account-resolution endpoint or organization authorization is implemented by this verifier.

## Runtime structure

| Concern | Location |
|---|---|
| Flask app, route registration, generic exception response | app.py |
| Bearer-token stub | api/services/auth.py |
| Web-only proxy headers | api/services/proxy_auth.py |
| Organization list/create placeholders | api/services/organizations.py |
| Supabase client and server-key check | api/services/supabase.py |
| Idempotency middleware/store | api/services/idempotency_middleware.py and api/utils/idempotency.py |
| Pagination and batch limits | api/utils/pagination.py and api/utils/batch.py |
| Response envelope and opcode registry | api/utils/envelope.py and api/utils/opcodes.py |
| Configuration | api/utils/config.py and .env.example |
| Test fixtures and behavior tests | tests/ |
| Vercel entry/build routing | vercel.json |
| Cross-repository requirements/contracts | https://github.com/andreafaith0605/glass-squid-specs/blob/main/Development/TRACEABILITY.md |

## Current routes and behavior

| Route | Access in current code | Current result |
|---|---|---|
| GET / | Public | API name/version and health/docs paths. |
| GET /api/health | Public | Health handler. |
| GET /api/organizations | Web proxy headers plus static bearer token | Validates pagination, then returns an empty collection. No Supabase membership query. |
| POST /api/organizations | Web proxy headers, static bearer token, Idempotency-Key | Accepts one object or bounded batch and returns placeholder UUIDs. No database write. |

Organization responses use a data/feedback envelope. The documented list pagination is page=1 and page_size=50 by default, bounded to 1–100. Batch create permits up to 25 objects. The web server injects X-Glass-Squid-Api-Proxy-Key and X-Glass-Squid-Web-Proxy-Key. These proxy keys are not a substitute for user authentication.

There is no Google/Supabase session endpoint. The separate verifier function only calls Supabase Auth `get_user(jwt)` and returns the trusted user ID and email; it does not resolve an account, check email confirmation, or authorize access. It is not called by current middleware or routes. There are also no implemented endpoints for organization membership/admin actions, categories, transactions, receipts/signed links, dashboard, history/audit projection, CSV export, fine types, fines, payments, verification, rejection, void, or waiver. Their intended data model is in the specs, not in live handlers.

## Important security and correctness gaps

1. api/services/auth.py compares the bearer value to a configured static token, then assigns that token string as actor_uuid. It does not validate a JWT/session, derive an account UUID, check verified school email, or enforce role/membership.
2. api/services/organizations.py returns placeholders. A 200/201 response is not evidence of persistence.
3. SupabaseService checks a server-role key type and creates a client; set_actor is a no-op. The current handlers do not set transaction-local glass_squid.actor_uuid or use the specified transactional RPC.
4. Idempotency state is process-local. It cannot guarantee replay behavior across serverless instances/restarts. It scopes by the current static actor, method, route, and key.
5. Supabase service-role access bypasses RLS. Before returning database rows, the backend must enforce every organization/role check and construct redacted response DTOs. Raw audit JSON and fine private fields must never be exposed indiscriminately.
6. The schema intentionally lacks physical foreign keys and relies on triggers plus server validation. The present service layer does not implement the required logical-reference validation or complete multi-row financial transaction.
7. Generic exception handling prevents exception details reaching clients, but the code logs exception traces; review data/secret exposure before connecting production credentials.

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

