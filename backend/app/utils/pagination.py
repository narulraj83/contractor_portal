"""Pagination + whitelisted sorting for list endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session


@dataclass
class PageParams:
    page: int = 1
    page_size: int = 20
    sort: str | None = None
    order: str = "desc"
    search: str | None = None


def page_params(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    sort: str | None = Query(None, max_length=50),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    search: str | None = Query(None, max_length=100),
) -> PageParams:
    return PageParams(page=page, page_size=page_size, sort=sort, order=order, search=search)


def paginate(
    db: Session,
    stmt,
    params: PageParams,
    sort_map: dict[str, Any],
    default_sort: Any,
    scalars: bool = True,
) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    col = sort_map.get(params.sort or "", None)
    if col is None:
        stmt = stmt.order_by(default_sort)
    else:
        stmt = stmt.order_by(col.asc() if params.order == "asc" else col.desc())
    stmt = stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)
    rows = list(db.scalars(stmt)) if scalars else list(db.execute(stmt))
    return rows, total


def page_response(items: list, total: int, params: PageParams) -> dict:
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
