"""Idempotency key storage for write operations."""
import time
import threading
from typing import Any, Optional
from api.utils.config import get_config


class IdempotencyStore:
    """Thread-safe in-memory idempotency key store with TTL."""

    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}
        self._lock = threading.RLock()

    def check_and_store(self, key: str, response: Any) -> tuple[bool, Any]:
        """
        Check if key exists. If not, store response and return (False, response).
        If exists, return (True, stored_response) for idempotent replay.
        """
        with self._lock:
            now = time.time()
            ttl = get_config()["idempotency_ttl"]

            # Clean expired entries
            expired = [k for k, (_, exp) in self._store.items() if exp < now]
            for k in expired:
                del self._store[k]

            if key in self._store:
                stored_response, _ = self._store[key]
                return True, stored_response

            expires_at = now + ttl
            self._store[key] = (response, expires_at)
            return False, response

    def clear(self):
        """Clear all stored keys (for testing)."""
        with self._lock:
            self._store.clear()


# Global instance
idempotency_store = IdempotencyStore()
