"""Application configuration from environment variables."""
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_config() -> dict:
    """Load and cache configuration from environment."""
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    return {
        "supabase_url": os.getenv("SUPABASE_URL"),
        "supabase_key": os.getenv("SUPABASE_KEY"),
        "cors_origins": [o.strip() for o in cors_origins.split(",") if o.strip()],
        "bearer_token": os.getenv("BEARER_TOKEN", "dev-token-change-in-production"),
        "api_proxy_key": os.getenv("GLASS_SQUID_API_PROXY_KEY"),
        "web_proxy_key": os.getenv("GLASS_SQUID_WEB_PROXY_KEY"),
        "idempotency_ttl": int(os.getenv("IDEMPOTENCY_TTL", "3600")),
    }


def validate_config() -> list[str]:
    """Validate required configuration. Returns list of missing keys."""
    config = get_config()
    missing = []
    if not config["supabase_url"]:
        missing.append("SUPABASE_URL")
    if not config["supabase_key"]:
        missing.append("SUPABASE_KEY")
    if not config["api_proxy_key"]:
        missing.append("GLASS_SQUID_API_PROXY_KEY")
    if not config["web_proxy_key"]:
        missing.append("GLASS_SQUID_WEB_PROXY_KEY")
    return missing
