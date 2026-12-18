from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from fastapi import status as http

from app.core.deps import UserContext, require
from app.models import WorkOrder
from app.schemas.common import Message, Page, RemarksIn
from app.schemas.work_order import AcknowledgeIn, AssignIn, ExtendIn, WorkOrderDetail, WorkOrderIn, WorkOrderOut
from app.services import work_order_service as svc
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/work-orders", tags=["Work Orders"])


@router.get("", response_model=Page[WorkOrderOut])
def list_work_orders(
    status: str | None = None, contractor_id: int | None = None, client_id: int | None = None,
    legal_entity_id: int | None = None, unit_id: int | None = None, validity: str | None = None,
    date_from: date | None = None, date_to: date | None = None,
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("work_order:view")),
):
    stmt = svc.list_stmt(ctx, status=status, contractor_id=contractor_id, client_id=client_id,
                         legal_entity_id=legal_entity_id, unit_id=unit_id, validity_status=validity,
                         date_from=date_from, date_to=date_to, search=params.search)
    rows, total = paginate(ctx.db, stmt, params, {
        "work_order_number": WorkOrder.work_order_number, "start_date": WorkOrder.start_date,
        "end_date": WorkOrder.end_date, "status": WorkOrder.status, "created_at": WorkOrder.created_at,
    }, WorkOrder.id.desc())
    return page_response([svc.to_out(ctx.db, w) for w in rows], total, params)


@router.post("", response_model=WorkOrderDetail, status_code=http.HTTP_201_CREATED)
def create(data: WorkOrderIn, ctx: UserContext = Depends(require("work_order:create"))):
    return svc.to_out(ctx.db, svc.create(ctx.db, ctx, data), detail=True)


@router.get("/{wo_id}", response_model=WorkOrderDetail)
def get_work_order(wo_id: int, ctx: UserContext = Depends(require("work_order:view"))):
    return svc.to_out(ctx.db, svc.get_work_order(ctx.db, ctx, wo_id), detail=True)


@router.put("/{wo_id}", response_model=WorkOrderDetail)
def update(wo_id: int, data: WorkOrderIn, ctx: UserContext = Depends(require("work_order:edit"))):
    return svc.to_out(ctx.db, svc.update(ctx.db, ctx, wo_id, data), detail=True)


@router.delete("/{wo_id}", response_model=Message)
def delete(wo_id: int, ctx: UserContext = Depends(require("work_order:delete"))):
    svc.delete(ctx.db, ctx, wo_id)
    return Message(message="Work order deleted.")


@router.post("/{wo_id}/assign", response_model=WorkOrderDetail)
def assign(wo_id: int, data: AssignIn, ctx: UserContext = Depends(require("work_order:create"))):
    return svc.to_out(ctx.db, svc.assign(ctx.db, ctx, wo_id, data.contractor_id), detail=True)


@router.post("/{wo_id}/acknowledge", response_model=WorkOrderDetail)
def acknowledge(wo_id: int, data: AcknowledgeIn, ctx: UserContext = Depends(require("work_order:acknowledge"))):
    return svc.to_out(ctx.db, svc.acknowledge(ctx.db, ctx, wo_id, data.remarks), detail=True)


@router.post("/{wo_id}/activate", response_model=WorkOrderDetail)
def activate(wo_id: int, ctx: UserContext = Depends(require("work_order:edit"))):
    return svc.to_out(ctx.db, svc.activate(ctx.db, ctx, wo_id), detail=True)


@router.post("/{wo_id}/extend", response_model=WorkOrderDetail)
def extend(wo_id: int, data: ExtendIn, ctx: UserContext = Depends(require("work_order:edit"))):
    return svc.to_out(ctx.db, svc.extend(ctx.db, ctx, wo_id, data), detail=True)


@router.post("/{wo_id}/complete", response_model=WorkOrderDetail)
def complete(wo_id: int, data: RemarksIn, ctx: UserContext = Depends(require("work_order:edit"))):
    return svc.to_out(ctx.db, svc.finish(ctx.db, ctx, wo_id, False, data.remarks), detail=True)


@router.post("/{wo_id}/close", response_model=WorkOrderDetail)
def close(wo_id: int, data: RemarksIn, ctx: UserContext = Depends(require("work_order:edit"))):
    return svc.to_out(ctx.db, svc.finish(ctx.db, ctx, wo_id, True, data.remarks), detail=True)
