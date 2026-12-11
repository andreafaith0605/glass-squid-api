# Glass Squid API - Development Guide

## Overview
Flask 3 backend for Glass Squid, deployed to Vercel via `@vercel/python`. Routes in `app.py`, logic in the `api/` package.

## Quick Start

### Local Development
```bash
cd glass-squid-api
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # Fill in values
flask run
# Runs on http://localhost:5000
```

### Vercel Development
```bash
npm i -g vercel
vercel dev
# Runs on http://localhost:3000 (proxies to Flask)
```

### Run Tests
```bash
pytest -v
# Or with coverage:
pytest --cov=api --cov-report=term-missing
```

## Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `SUPABASE_URL` | Yes | Supabase project URL | - |
| `SUPABASE_KEY` | Yes | Supabase server key (secret key or legacy service-role JWT) | - |
| `CORS_ORIGINS` | No | Comma-separated allowed origins | `http://localhost:3000,http://localhost:5173` |
| `BEARER_TOKEN` | No | Static bearer token for stub auth | `replace-with-a-long-random-string` |
| `GLASS_SQUID_API_PROXY_KEY` | Yes | Private key injected by the web proxy | - |
| `GLASS_SQUID_WEB_PROXY_KEY` | Yes | Private key injected by the web proxy | - |
| `IDEMPOTENCY_TTL` | No | Idempotency key TTL in seconds | `3600` |
| `PORT` | No | Local Flask port | `5000` |

### Required for Production
- `SUPABASE_URL` - From Supabase dashboard → Settings → API
- `SUPABASE_KEY` - A Supabase secret key, or a legacy `service_role` JWT, from the Supabase dashboard
- `CORS_ORIGINS` - Your frontend URL(s), e.g., `https://your-app.vercel.app`
- `BEARER_TOKEN` - Generate a secure random token
- `GLASS_SQUID_API_PROXY_KEY` and `GLASS_SQUID_WEB_PROXY_KEY` - Generate distinct secrets and configure the same values on the web deployment. Do not expose or log either value.

## Project Structure
`app.py` owns URL-to-handler registration. Endpoint behavior belongs in the
small modules under `api/services/`; shared concerns belong in `api/utils/`.

```
glass-squid-api/
├── app.py                 # Flask entry point, Vercel routes here
├── vercel.json            # Vercel config (routes → app.py)
├── requirements.txt       # Pinned dependencies
├── CLAUDE.md              # This file
├── api/
│   ├── __init__.py
│   ├── routes/            # HTTP route handlers
│   │   ├── __init__.py
│   │   ├── health.py      # GET /api/health
│   │   └── organizations.py  # Stub org routes
│   ├── services/          # Business logic & external integrations
│   │   ├── __init__.py
│   │   ├── supabase.py    # Supabase client wrapper
│   │   ├── auth.py        # Bearer token middleware
│   │   ├── cors.py        # CORS middleware
│   │   └── idempotency_middleware.py  # Idempotency decorator
│   ├── models/            # Data models (future)
│   ├── utils/             # Shared utilities
│   │   ├── __init__.py
│   │   ├── config.py      # Env config loading
│   │   ├── envelope.py    # Response envelope {data, feedback}
│   │   ├── opcodes.py     # Operation code registry
│   │   └── idempotency.py # In-memory idempotency store
│   └── __init__.py
└── tests/
    ├── conftest.py        # Pytest fixtures & mocks
    ├── test_health.py
    ├── test_auth.py
    ├── test_idempotency.py
    ├── test_cors.py
    └── test_envelope.py
```

## API Conventions

### Response Envelope
Every response uses:
```json
{
  "data": <any>,
  "feedback": {
    "opCode": "<OP_CODE>",
    "message": "<human-readable>"
  }
}
```

### Operation Codes (in `api/utils/opcodes.py`)
| Code | HTTP | Meaning |
|------|------|---------|
| `OK` | 200 | Success |
| `CREATED` | 201 | Resource created |
| `BAD_REQUEST` | 400 | Invalid input |
| `UNAUTHORIZED` | 401 | Missing/invalid auth |
| `FORBIDDEN` | 403 | Authenticated but not allowed |
| `NOT_FOUND` | 404 | Resource doesn't exist |
| `CONFLICT` | 409 | Resource conflict |
| `UNPROCESSABLE` | 422 | Validation failed |
| `INTERNAL_ERROR` | 500 | Server error |
| `IDEMPOTENT_REPLAY` | 200/201 | Duplicate request accepted |

### Idempotency
- Write operations (POST, PUT, PATCH, DELETE) require `Idempotency-Key` header
- Same key + same route = same response (stored for `IDEMPOTENCY_TTL` seconds)
- Replay returns `opCode: IDEMPOTENT_REPLAY`

### Authentication (Stub)
- `Authorization: Bearer <token>` header required on protected routes
- Token validated against `BEARER_TOKEN` env var
- Returns `UNAUTHORIZED` if missing or invalid
- **TODO**: Replace with Supabase Auth + Google Sign-In per spec

### CORS
- Allow-list from `CORS_ORIGINS` env var
- Credentials allowed
- Preflight (OPTIONS) handled automatically

### Web proxy
- Web-only operations require `X-Glass-Squid-Api-Proxy-Key` and `X-Glass-Squid-Web-Proxy-Key`, which the Nuxt server injects.
- `GET /api/health` remains open for direct health checks.

## Database
- Schema: `glass-squid-specs/Design/db-schema/v1.0.0.sql`
- Run in Supabase SQL Editor (comment out `pg_advisory_xact_lock` line 16)
- Flask uses `SUPABASE_KEY` → bypasses RLS, enforces org checks in code
- Tables: `account`, `organization`, `membership`, `category`, `fine_type`, `fine`, `financial_transaction`, `transaction_private`, `receipt`, `audit_event`, `setting`
- Views: `fine_state`, `category_budget`, `organization_dashboard`

## Vercel Deployment
1. Push to GitHub
2. Import in Vercel
3. Add environment variables in Vercel dashboard
4. Deploy

### Vercel Limits (Hobby)
- **10s max execution** - Keep requests fast; paginate lists, batch writes
- **50MB max bundle** - Dependencies are minimal
- **Serverless** - No persistent connections; each request is independent

## Adapting from Instructor Prompt
The original prompt referenced paths that don't match this repo:
- `*-specs/planning/business-logic.md` → `../glass-squid-specs/Analysis/business-logic-v1.1.md`
- `*-specs/development/migration/*.sql` → `../glass-squid-specs/Design/db-schema/v1.0.0.sql` (baseline only, no forward migrations)
- `*-specs/design/` → `../glass-squid-specs/Design/`
- `*-api/` → `glass-squid-api/` (this repo)

API contracts derived from `business-logic-v1.1.md` since no separate API spec exists yet (see `../glass-squid-specs/Development/skills/08_API.md`).

## Next Steps
1. Implement real Supabase queries in `api/services/supabase.py`
2. Add organization/membership/transaction routes per business logic
3. Replace bearer stub with Supabase Auth integration
4. Add request validation (Pydantic/marshmallow)
5. Implement idempotency with Redis for production (current: in-memory)
6. Add structured logging & monitoring
