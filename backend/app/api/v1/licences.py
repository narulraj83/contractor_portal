from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi import status as http
from sqlalchemy import select

from app.core.deps import UserContext, require
from app.models import AuditLog, ContractorLicence, LicenceRenewal
from app.schemas.common import Message, Page, RemarksIn, RequiredRemarksIn
from app.schemas.licence import LicenceIn, LicenceOut, RenewalDecisionIn, RenewalIn, RenewalOut
from app.services import licence_service as svc
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/licences", tags=["Licences"])


@router.get("", response_model=Page[LicenceOut])
def list_licences(
    contractor_id: int | None = None, client_id: int | None = None, legal_entity_id: int | None = None,
    unit_id: int | None = None, licence_type: str | None = None, approval_status: str | None = None,
    validity: str | None = None, expiring_within: int | None = None,
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("licence:view")),
):
    stmt = svc.list_stmt(ctx, contractor_id=contractor_id, client_id=client_id, legal_entity_id=legal_entity_id,
                         unit_id=unit_id, licence_type=licence_type, approval_status=approval_status,
                         validity_status=validity, expiring_within=expiring_within, search=params.search)
    rows, total = paginate(ctx.db, stmt, params, {
        "licence_number": ContractorLicence.licence_number, "expiry_date": ContractorLicence.expiry_date,
        "issue_date": ContractorLicence.issue_date, "approval_status": ContractorLicence.approval_status,
        "created_at": ContractorLicence.created_at,
    }, ContractorLicence.expiry_date.asc())
    return page_response([svc.to_out(ctx.db, x) for x in rows], total, params)


@router.post("", response_model=LicenceOut, status_code=http.HTTP_201_CREATED)
def create(data: LicenceIn, ctx: UserContext = Depends(require("licence:create"))):
    return svc.to_out(ctx.db, svc.create(ctx.db, ctx, data))


@router.get("/renewals", response_model=Page[RenewalOut])
def list_renewals(status: str | None = None, licence_id: int | None = None,
                  params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("licence:view"))):
    stmt = svc.renewals_stmt(ctx, status=status, licence_id=licence_id)
    rows, total = paginate(ctx.db, stmt, params, {"submitted_at": LicenceRenewal.submitted_at,
                                                  "created_at": LicenceRenewal.created_at}, LicenceRenewal.id.desc())
    return page_response([svc.renewal_out(r) for r in rows], total, params)


@router.get("/renewals/{renewal_id}", response_model=RenewalOut)
def get_renewal(renewal_id: int, ctx: UserContext = Depends(require("licence:view"))):
    return svc.renewal_out(svc.get_renewal(ctx.db, ctx, renewal_id))


@router.put("/renewals/{renewal_id}", response_model=RenewalOut)
def update_renewal(renewal_id: int, data: RenewalIn, ctx: UserContext = Depends(require("licence:create"))):
    return svc.renewal_out(svc.update_renewal(ctx.db, ctx, renewal_id, data))


@router.post("/renewals/{renewal_id}/submit", response_model=RenewalOut)
def submit_renewal(renewal_id: int, ctx: UserContext = Depends(require("licence:submit"))):
    return svc.renewal_out(svc.submit_renewal(ctx.db, ctx, renewal_id))


@router.get("/{licence_id}", response_model=LicenceOut)
def get_licence(licence_id: int, ctx: UserContext = Depends(require("licence:view"))):
    return svc.to_out(ctx.db, svc.get_licence(ctx.db, ctx, licence_id))


@router.put("/{licence_id}", response_model=LicenceOut)
def update(licence_id: int, data: LicenceIn, ctx: UserContext = Depends(require("licence:edit"))):
    return svc.to_out(ctx.db, svc.update(ctx.db, ctx, licence_id, data))


@router.delete("/{licence_id}", response_model=Message)
def delete(licence_id: int, ctx: UserContext = Depends(require("licence:delete"))):
    svc.delete(ctx.db, ctx, licence_id)
    return Message(message="Licence deleted.")


@router.post("/{licence_id}/submit", response_model=LicenceOut)
def submit(licence_id: int, ctx: UserContext = Depends(require("licence:submit"))):
    return svc.to_out(ctx.db, svc.submit(ctx.db, ctx, licence_id))


@router.post("/{licence_id}/approve", response_model=LicenceOut)
def approve(licence_id: int, data: RemarksIn, ctx: UserContext = Depends(require("licence:approve"))):
    return svc.to_out(ctx.db, svc.review(ctx.db, ctx, licence_id, True, data.remarks))


@router.post("/{licence_id}/reject", response_model=LicenceOut)
def reject(licence_id: int, data: RequiredRemarksIn, ctx: UserContext = Depends(require("licence:reject"))):
    return svc.to_out(ctx.db, svc.review(ctx.db, ctx, licence_id, False, data.remarks))


@router.get("/{licence_id}/renewal-prefill")
def renewal_prefill(licence_id: int, ctx: UserContext = Depends(require("licence:create"))):
    return svc.renewal_prefill(ctx.db, ctx, licence_id)


@router.post("/{licence_id}/renew", response_model=RenewalOut, status_code=http.HTTP_201_CREATED)
def renew(licence_id: int, data: RenewalIn, ctx: UserContext = Depends(require("licence:create"))):
    return svc.renewal_out(svc.apply_renewal(ctx.db, ctx, licence_id, data))


@router.post("/{licence_id}/approve-renewal", response_model=RenewalOut)
def approve_renewal(licence_id: int, data: RenewalDecisionIn, ctx: UserContext = Depends(require("licence:approve"))):
    return svc.renewal_out(svc.review_renewal(ctx.db, ctx, licence_id, data.renewal_id, True, data.remarks))


@router.post("/{licence_id}/reject-renewal", response_model=RenewalOut)
def reject_renewal(licence_id: int, data: RenewalDecisionIn, ctx: UserContext = Depends(require("licence:reject"))):
    return svc.renewal_out(svc.review_renewal(ctx.db, ctx, licence_id, data.renewal_id, False, data.remarks))


@router.get("/{licence_id}/history")
def history(licence_id: int, ctx: UserContext = Depends(require("licence:view"))):
    lic = svc.get_licence(ctx.db, ctx, licence_id)
    renewals = [svc.renewal_out(r) for r in lic.renewals]
    events = ctx.db.scalars(select(AuditLog).where(AuditLog.entity_type == "licence", AuditLog.entity_id == lic.id)
                            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()))
    return {"renewals": renewals[::-1], "events": [
        {"id": e.id, "action": e.action, "summary": e.summary, "username": e.username, "created_at": e.created_at}
        for e in events]}
