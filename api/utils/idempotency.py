"""Thread-safe, in-memory storage for idempotent write results."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import threading
import time
from typing import Any

from api.utils.config import get_config


@dataclass
class _Entry:
    # A request that is still executing must never expire: expiring it could
    # allow a second, concurrent request to perform the same write.
    expires_at: float | None
    complete: threading.Event
    response: Any = None


class IdempotencyStore:
    """Coordinates identical requests and retains their completed response."""

    def __init__(self):
        self._store: dict[str, _Entry] = {}
        self._lock = threading.RLock()

    def claim(self, key: str) -> tuple[bool, Any]:
        """Claim a key, or wait for and return an existing completed result."""
        with self._lock:
            self._remove_expired()
            entry = self._store.get(key)
            if entry is None:
                self._store[key] = _Entry(expires_at=None, complete=threading.Event())
                return True, None

        # Never hold the store lock while the owner performs the write.
        entry.complete.wait()
        with self._lock:
            completed_entry = self._store.get(key)
            if completed_entry is None:
                return self.claim(key)  # The owner failed; retry safely.
            return False, deepcopy(completed_entry.response)

    def store_result(self, key: str, response: Any) -> None:
        """Store the owner's result and release duplicate requests."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                raise KeyError("Idempotency key was not claimed")
            entry.response = deepcopy(response)
            # Start the retention period only after the result is available.
            entry.expires_at = time.time() + get_config()["idempotency_ttl"]
            entry.complete.set()

    def release(self, key: str) -> None:
        """Release a failed claim so the same key can be retried."""
        with self._lock:
            entry = self._store.pop(key, None)
            if entry:
                entry.complete.set()

    def _remove_expired(self) -> None:
        now = time.time()
        expired = [
            key for key, entry in self._store.items()
            if entry.expires_at is not None and entry.expires_at < now
        ]
        for key in expired:
            entry = self._store.pop(key)
            entry.complete.set()

    def clear(self):
        """Clear all stored keys (for testing)."""
        with self._lock:
            for entry in self._store.values():
                entry.complete.set()
            self._store.clear()


# Global instance
idempotency_store = IdempotencyStore()
