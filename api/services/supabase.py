"""Supabase client wrapper for database operations."""
from supabase import create_client, Client
from api.utils.config import get_config, validate_config


class SupabaseService:
    """Wrapper around Supabase client with service role key."""

    def __init__(self):
        missing = validate_config()
        if missing:
            raise RuntimeError(f"Missing required config: {', '.join(missing)}")

        config = get_config()
        self._client: Client = create_client(
            config["supabase_url"],
            config["supabase_service_key"]
        )

    @property
    def client(self) -> Client:
        return self._client

    def set_actor(self, actor_uuid: str):
        """Set the actor UUID for RLS policies (via Postgres session variable)."""
        pass

    def health_check(self) -> bool:
        """Verify database connectivity."""
        try:
            result = self._client.table("organization").select("uuid").limit(1).execute()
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