"""Helper bersama router data."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Query, Request

from app.mocks.store import MockStore

Json = dict[str, Any]
SEV_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def get_store(request: Request) -> MockStore:
    return request.app.state.store


Store = Annotated[MockStore, Depends(get_store)]
Page = Annotated[int, Query(ge=1)]
Size = Annotated[int, Query(ge=1, le=100)]  # pageSize maksimum 100


def paginate(items: list[Json], page: int, size: int) -> Json:
    start = (page - 1) * size
    return {
        "items": items[start : start + size],
        "total": len(items),
        "page": page,
        "pageSize": size,
    }
