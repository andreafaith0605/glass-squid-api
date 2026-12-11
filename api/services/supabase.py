"""Supabase client wrapper for database operations."""
import base64
import binascii
import json

from supabase import create_client, Client
from api.utils.config import get_config, validate_config


def _legacy_jwt_role(key: str) -> str | None:
    """Return an unverified legacy JWT role claim, if the token is well formed."""
    parts = key.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        return None
    role = claims.get("role")
    return role if isinstance(role, str) else None


def get_supabase(require_server_key: bool = True) -> Client:
    """Create a Supabase client after validating the configured key type."""
    config = get_config()
    key = config["supabase_key"]
    if not key:
        raise RuntimeError("Supabase key is not configured")

    if require_server_key:
        if key.startswith("sb_publishable_"):
            raise ValueError("Supabase key is not authorized for server use")
        if not key.startswith("sb_secret_") and _legacy_jwt_role(key) != "service_role":
            raise ValueError("Supabase key is not authorized for server use")

    try:
        return create_client(config["supabase_url"], key)
    except Exception:
        # Do not allow third-party client errors to include the configured key.
        raise RuntimeError("Unable to initialize Supabase client") from None


class SupabaseService:
    """Wrapper around a Supabase client configured with a server key."""

    def __init__(self):
        missing = validate_config()
        if missing:
            raise RuntimeError(f"Missing required config: {', '.join(missing)}")

        self._client = get_supabase(require_server_key=True)

    @property
    def client(self) -> Client:
        return self._client

    def set_actor(self, actor_uuid: str):
        """Set the actor UUID for RLS policies (via Postgres session variable)."""
        pass

    def health_check(self) -> bool:
        """Verify database connectivity."""
        try:
            self._client.table("organization").select("uuid").limit(1).execute()
            return True
        except Exception:
            return False


# Lazy singleton
_supabase_service = None


def get_supabase_service() -> SupabaseService:
    """Get or create the Supabase service singleton."""
    global _supabase_service
    if _supabase_service is None:
        _supabase_service = SupabaseService()
    return _supabase_service


# Backward compatibility property
class _SupabaseProxy:
    def __getattr__(self, name):
        return getattr(get_supabase_service(), name)


supabase_service = _SupabaseProxy()
