from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.core.deps import UserContext, require
from app.services import audit_service, report_service
from app.utils.dates import today
from app.utils.export import to_pdf, to_xlsx
from app.utils.pagination import PageParams, page_params

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("")
def catalogue(ctx: UserContext = Depends(require("report:view"))):
    return report_service.catalogue()


@router.get("/{key}")
def run_report(
    key: str,
    format: str = Query("json", pattern="^(json|xlsx|pdf)$"),
    client_id: int | None = None, legal_entity_id: int | None = None, unit_id: int | None = None,
    contractor_id: int | None = None, status: str | None = None, date_from: date | None = None,
    date_to: date | None = None, days: int | None = Query(None, ge=0, le=3650),
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("report:view")),
):
    filters = {"client_id": client_id, "legal_entity_id": legal_entity_id, "unit_id": unit_id,
               "contractor_id": contractor_id, "status": status, "date_from": date_from, "date_to": date_to,
               "days": days}
    rep, rows = report_service.run(ctx.db, ctx, key, filters, params.search, params.sort, params.order)
    if format == "json":
        start = (params.page - 1) * params.page_size
        return {"key": rep.key, "title": rep.title, "columns": rep.columns, "total": len(rows),
                "page": params.page, "page_size": params.page_size, "items": rows[start:start + params.page_size]}
    applied = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in filters.items() if v) or "none"
    subtitle = f"Generated {today():%d-%m-%Y} by {ctx.user.full_name} | Filters: {applied} | Records: {len(rows)}"
    audit_service.log(ctx.db, ctx, "EXPORTED", "report", None, f"{rep.title} exported as {format.upper()} ({len(rows)} rows)")
    ctx.db.commit()
    name = f"{rep.key}_{today():%Y%m%d}.{format}"
    if format == "xlsx":
        content, media = to_xlsx(rep.title, rep.columns, rows, subtitle), \
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content, media = to_pdf(rep.title, rep.columns, rows, subtitle), "application/pdf"
    return Response(content, media_type=media,
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
