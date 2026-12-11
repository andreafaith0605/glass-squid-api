"""Shared validation for bounded batch writes."""
from typing import Any

# Keeping batches small bounds serial database work well below Vercel Hobby's
# 10-second request limit.  Individual operations should still be efficient.
MAX_BATCH_SIZE = 25


def validate_batch_size(items: Any) -> str | None:
    """Return an error when a batch is not a safe-sized JSON array."""
    if not isinstance(items, list):
        return "Batch payload must be a JSON array"
    if not items:
        return "Batch payload must not be empty"
    if len(items) > MAX_BATCH_SIZE:
        return f"Batch payload must contain at most {MAX_BATCH_SIZE} items"
    return None
