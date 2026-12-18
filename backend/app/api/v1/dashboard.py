from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends

from app.core.deps import UserContext, require
from app.core.exceptions import Forbidden
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/contractor")
def contractor_dashboard(ctx: UserContext = Depends(require("dashboard:contractor"))):
    if not ctx.is_contractor:
        raise Forbidden("The contractor dashboard is available to contractor users.")
    return dashboard_service.contractor_dashboard(ctx.db, ctx)


@router.get("/admin")
def admin_dashboard(
    client_id: int | None = None, legal_entity_id: int | None = None, unit_id: int | None = None,
    contractor_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
    ctx: UserContext = Depends(require("dashboard:admin")),
):
    return dashboard_service.admin_dashboard(ctx.db, ctx, {
        "client_id": client_id, "legal_entity_id": legal_entity_id, "unit_id": unit_id,
        "contractor_id": contractor_id, "date_from": date_from, "date_to": date_to,
    })
