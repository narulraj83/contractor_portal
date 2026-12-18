from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from fastapi import status as http
from pydantic import BaseModel, Field

from app.core.deps import UserContext, get_current_context, require
from app.core.exceptions import NotFound
from app.models import Contractor
from app.schemas.common import Page, RemarksIn, RequiredRemarksIn
from app.schemas.contractor import (
    ApprovalOut,
    Completeness,
    ContractorIn,
    ContractorListItem,
    ContractorOut,
)
from app.services import contractor_service as svc
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/contractors", tags=["Contractors"])


class ApproveIn(RemarksIn):
    activate: bool = Field(default=False, description="Activate immediately after approval")


class ActivationIn(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)


@router.get("", response_model=Page[ContractorListItem])
def list_contractors(
    status: str | None = None, client_id: int | None = None, legal_entity_id: int | None = None,
    unit_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("contractor:view")),
):
    stmt = svc.list_stmt(ctx, status=status, client_id=client_id, legal_entity_id=legal_entity_id,
                         unit_id=unit_id, date_from=date_from, date_to=date_to, search=params.search)
    rows, total = paginate(ctx.db, stmt, params, {
        "name": Contractor.name, "reference_no": Contractor.reference_no, "status": Contractor.status,
        "submitted_at": Contractor.submitted_at, "created_at": Contractor.created_at,
    }, Contractor.id.desc())
    return page_response([svc.list_item(c) for c in rows], total, params)


@router.get("/me", response_model=ContractorOut)
def my_contractor(ctx: UserContext = Depends(require("contractor:view"))):
    if not ctx.contractor_id:
        raise NotFound("No contractor registration is linked to your account.")
    return svc.to_out(svc.get_contractor(ctx.db, ctx, ctx.contractor_id), ctx)


@router.post("", response_model=ContractorOut, status_code=http.HTTP_201_CREATED)
def create_contractor(data: ContractorIn, ctx: UserContext = Depends(require("contractor:create"))):
    return svc.to_out(svc.create(ctx.db, ctx, data), ctx)


@router.get("/{contractor_id}", response_model=ContractorOut)
def get_contractor(contractor_id: int, ctx: UserContext = Depends(require("contractor:view"))):
    return svc.to_out(svc.get_contractor(ctx.db, ctx, contractor_id), ctx)


@router.put("/{contractor_id}", response_model=ContractorOut)
def update_contractor(contractor_id: int, data: ContractorIn, ctx: UserContext = Depends(require("contractor:edit"))):
    return svc.to_out(svc.update(ctx.db, ctx, contractor_id, data), ctx)


@router.get("/{contractor_id}/completeness", response_model=Completeness)
def completeness(contractor_id: int, ctx: UserContext = Depends(require("contractor:view"))):
    return svc.completeness(ctx.db, svc.get_contractor(ctx.db, ctx, contractor_id))


@router.post("/{contractor_id}/submit", response_model=ContractorOut)
def submit(contractor_id: int, ctx: UserContext = Depends(require("contractor:submit"))):
    return svc.to_out(svc.submit(ctx.db, ctx, contractor_id), ctx)


@router.post("/{contractor_id}/start-review", response_model=ContractorOut)
def start_review(contractor_id: int, ctx: UserContext = Depends(require("contractor:approve"))):
    return svc.to_out(svc.start_review(ctx.db, ctx, contractor_id), ctx)


@router.post("/{contractor_id}/approve", response_model=ContractorOut)
def approve(contractor_id: int, data: ApproveIn, ctx: UserContext = Depends(require("contractor:approve"))):
    return svc.to_out(svc.approve(ctx.db, ctx, contractor_id, data.remarks, data.activate), ctx)


@router.post("/{contractor_id}/reject", response_model=ContractorOut)
def reject(contractor_id: int, data: RequiredRemarksIn, ctx: UserContext = Depends(require("contractor:reject"))):
    return svc.to_out(svc.reject(ctx.db, ctx, contractor_id, data.remarks), ctx)


@router.post("/{contractor_id}/activate", response_model=ContractorOut)
def activate(contractor_id: int, data: ActivationIn, ctx: UserContext = Depends(require("contractor:activate"))):
    return svc.to_out(svc.set_active(ctx.db, ctx, contractor_id, True, data.remarks), ctx)


@router.post("/{contractor_id}/deactivate", response_model=ContractorOut)
def deactivate(contractor_id: int, data: RequiredRemarksIn, ctx: UserContext = Depends(require("contractor:activate"))):
    return svc.to_out(svc.set_active(ctx.db, ctx, contractor_id, False, data.remarks), ctx)


@router.get("/{contractor_id}/history", response_model=list[ApprovalOut])
def history(contractor_id: int, ctx: UserContext = Depends(get_current_context)):
    ctx.require("contractor:view")
    return svc.history(ctx.db, ctx, contractor_id)
