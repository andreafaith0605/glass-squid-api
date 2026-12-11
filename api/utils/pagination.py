"""Validation and metadata for paginated list endpoints."""
from dataclasses import dataclass
from flask import request

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def get_pagination() -> tuple[Pagination | None, str | None]:
    """Parse positive `page` and bounded `page_size` parameters."""
    try:
        page = int(request.args.get("page", "1"))
        page_size = int(request.args.get("page_size", str(DEFAULT_PAGE_SIZE)))
    except ValueError:
        return None, "page and page_size must be integers"
    if page < 1:
        return None, "page must be at least 1"
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        return None, f"page_size must be between 1 and {MAX_PAGE_SIZE}"
    return Pagination(page, page_size), None


def pagination_data(pagination: Pagination, item_count: int) -> dict:
    return {"page": pagination.page, "pageSize": pagination.page_size, "count": item_count}
