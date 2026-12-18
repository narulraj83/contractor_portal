"""Contractor licences (DRAFT → SUBMITTED → APPROVED | REJECTED) and renewals.
An approved renewal updates the licence; the previous values stay in the renewal row (history)."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.core.exceptions import BusinessRuleViolation, Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.models import (
    ContractorClientMapping,
    ContractorLicence,
    Employee,
    EmployeeWorkOrderMapping,
    LicenceRenewal,
    LookupValue,
)
from app.models.enums import ApprovalStatus as AS
from app.models.enums import ContractorStatus, DocumentEntity, EmployeeStatus, LookupCategory
from app.schemas.licence import LicenceIn, LicenceOut, RenewalIn, RenewalOut
from app.services import audit_service, document_service, notification_service
from app.services.notification_service import Event
from app.services.settings_service import get_setting
from app.utils.dates import days_until, today, validity

OPEN_RENEWAL = (AS.DRAFT, AS.SUBMITTED)


# ---------- helpers ----------
def licence_types(db: Session) -> dict[str, LookupValue]:
    return {lv.code: lv for lv in db.scalars(select(LookupValue).where(
        LookupValue.category == LookupCategory.LICENCE_TYPE, LookupValue.is_active.is_(True)))}


def mandatory_types(db: Session) -> list[str]:
    return [c for c, lv in licence_types(db).items() if (lv.attributes or {}).get("mandatory")]


def deployed_count(db: Session, contractor_id: int, unit_id: int) -> int:
    return db.scalar(select(func.count(EmployeeWorkOrderMapping.id)).join(
        Employee, Employee.id == EmployeeWorkOrderMapping.employee_id).where(
        EmployeeWorkOrderMapping.contractor_id == contractor_id, EmployeeWorkOrderMapping.unit_id == unit_id,
        EmployeeWorkOrderMapping.is_current.is_(True), Employee.status == EmployeeStatus.ACTIVE,
        Employee.is_deleted.is_(False))) or 0


def valid_licences(db: Session, contractor_id: int, unit_id: int, on: date | None = None) -> list[ContractorLicence]:
    d = on or today()
    return list(db.scalars(select(ContractorLicence).where(
        ContractorLicence.contractor_id == contractor_id, ContractorLicence.unit_id == unit_id,
        ContractorLicence.approval_status == AS.APPROVED, ContractorLicence.is_deleted.is_(False),
        # a renewed licence stays continuously valid even if the new term starts later
        or_(ContractorLicence.issue_date <= d, ContractorLicence.renewal_count > 0),
        ContractorLicence.expiry_date >= d)))


def check_deployment(db: Session, contractor_id: int, unit_id: int, additional: int = 1,
                     on: date | None = None) -> None:
    """Mandatory licences must be valid at the unit, and (if enforced) the licensed manpower
    must not be exceeded by current + `additional` deployments."""
    lic = valid_licences(db, contractor_id, unit_id, on)
    types = licence_types(db)
    mandatory = mandatory_types(db)
    have = {licence.licence_type for licence in lic}
    missing = [types[t].label for t in mandatory if t not in have]
    if missing:
        raise BusinessRuleViolation(
            "Deployment blocked: mandatory licence missing or expired at this unit — " + ", ".join(missing) + ".",
            details=[{"field": "licence", "message": m} for m in missing], code="licence_invalid")
    if not get_setting(db, "licence.enforce_manpower") or not lic:
        return
    relevant = [x for x in lic if x.licence_type in mandatory] or lic
    capacity = max(x.approved_manpower for x in relevant)
    current = deployed_count(db, contractor_id, unit_id)
    if current + additional > capacity:
        raise BusinessRuleViolation(
            f"Deployment blocked: licensed manpower at this unit is {capacity}; {current} already deployed.",
            details=[{"field": "approved_manpower", "message": f"Licence limit {capacity}, deployed {current}"}],
            code="licence_manpower_exceeded")


def to_out(db: Session, lic: ContractorLicence) -> dict:
    data = LicenceOut.model_validate(lic).model_dump()
    types = licence_types(db)
    lv = types.get(lic.licence_type)
    data["licence_type_label"] = lv.label if lv else lic.licence_type
    data["is_mandatory_type"] = bool(lv and (lv.attributes or {}).get("mandatory"))
    warn = get_setting(db, "validity.expiring_window_days")
    start = None if lic.renewal_count else lic.issue_date
    data["validity"] = validity(lic.expiry_date, warn, start) if lic.approval_status == AS.APPROVED else None
    data["days_to_expiry"] = days_until(lic.expiry_date)
    data["deployed_count"] = deployed_count(db, lic.contractor_id, lic.unit_id)
    open_r = db.scalar(select(LicenceRenewal).where(LicenceRenewal.licence_id == lic.id,
                                                    LicenceRenewal.status.in_(OPEN_RENEWAL)))
    data["open_renewal_id"] = open_r.id if open_r else None
    data["open_renewal_status"] = open_r.status if open_r else None
    return data


def renewal_out(r: LicenceRenewal) -> dict:
    data = RenewalOut.model_validate(r).model_dump()
    data["licence_number"] = r.licence.licence_number
    data["licence_type"] = r.licence.licence_type
    data["unit_name"] = r.licence.unit_name
    return data


def get_licence(db: Session, ctx: UserContext, licence_id: int) -> ContractorLicence:
    lic = db.get(ContractorLicence, licence_id)
    if lic is None or lic.is_deleted:
        raise NotFound("Licence not found.")
    ctx.ensure_record(lic.contractor_id, lic.unit_id)
    return lic


def list_stmt(ctx: UserContext, *, contractor_id=None, client_id=None, legal_entity_id=None, unit_id=None,
              licence_type=None, approval_status=None, validity_status=None, expiring_within=None, search=None):
    stmt = select(ContractorLicence).where(ContractorLicence.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, ContractorLicence.contractor_id, ContractorLicence.unit_id)
    if not ctx.is_contractor:
        stmt = stmt.where(ContractorLicence.approval_status != AS.DRAFT)
    for col, val in ((ContractorLicence.contractor_id, contractor_id), (ContractorLicence.client_id, client_id),
                     (ContractorLicence.legal_entity_id, legal_entity_id), (ContractorLicence.unit_id, unit_id),
                     (ContractorLicence.licence_type, licence_type)):
        if val:
            stmt = stmt.where(col == val)
    if approval_status:
        stmt = stmt.where(ContractorLicence.approval_status.in_(approval_status.split(",")))
    t = today()
    if validity_status:
        stmt = stmt.where(ContractorLicence.approval_status == AS.APPROVED)
        if validity_status == "EXPIRED":
            stmt = stmt.where(ContractorLicence.expiry_date < t)
        elif validity_status == "EXPIRING":
            # resolved in the caller's settings window
            stmt = stmt.where(ContractorLicence.expiry_date >= t,
                              ContractorLicence.expiry_date <= t + timedelta(days=expiring_within or 30))
        elif validity_status == "VALID":
            stmt = stmt.where(ContractorLicence.expiry_date >= t)
    elif expiring_within is not None:
        stmt = stmt.where(ContractorLicence.expiry_date <= t + timedelta(days=expiring_within))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(ContractorLicence.licence_number.ilike(like),
                              ContractorLicence.issuing_authority.ilike(like)))
    return stmt


# ---------- licence CRUD / workflow ----------
def _validate(db: Session, ctx: UserContext, contractor_id: int, data: LicenceIn) -> None:
    errors = []
    if data.licence_type not in licence_types(db):
        errors.append({"field": "licence_type", "message": "Unknown licence type"})
    if data.issue_date > today():
        errors.append({"field": "issue_date", "message": "Issue date cannot be in the future"})
    mapping = db.scalar(select(ContractorClientMapping).where(
        ContractorClientMapping.contractor_id == contractor_id, ContractorClientMapping.unit_id == data.unit_id))
    if mapping is None or mapping.client_id != data.client_id or mapping.legal_entity_id != data.legal_entity_id:
        errors.append({"field": "unit_id", "message": "Unit is not mapped to the contractor"})
    if errors:
        raise ValidationFailed("Please correct the licence details.", details=errors)


def _check_unique(db: Session, data: LicenceIn, licence_id: int | None = None) -> None:
    stmt = select(ContractorLicence.id).where(
        func.upper(ContractorLicence.licence_number) == data.licence_number.upper(),
        ContractorLicence.licence_type == data.licence_type, ContractorLicence.unit_id == data.unit_id,
        ContractorLicence.is_deleted.is_(False))
    if licence_id:
        stmt = stmt.where(ContractorLicence.id != licence_id)
    if db.scalar(stmt):
        raise Conflict("This licence number is already registered for the unit.",
                       details=[{"field": "licence_number", "message": "Already registered"}])


def create(db: Session, ctx: UserContext, data: LicenceIn) -> ContractorLicence:
    if not ctx.is_contractor:
        raise Forbidden("Licences are added by contractor users.")
    from app.services.contractor_service import get_contractor
    c = get_contractor(db, ctx, ctx.contractor_id)
    if c.status not in (ContractorStatus.APPROVED, ContractorStatus.ACTIVE):
        raise BusinessRuleViolation("Licences can be added after the contractor registration is approved.")
    _validate(db, ctx, c.id, data)
    _check_unique(db, data)
    lic = ContractorLicence(contractor_id=c.id, approval_status=AS.DRAFT, created_by=ctx.id,
                            **data.model_dump())
    db.add(lic)
    db.flush()
    audit_service.log(db, ctx, "CREATED", "licence", lic.id, f"Licence {lic.licence_number} added",
                      contractor_id=c.id)
    db.commit()
    return lic


def update(db: Session, ctx: UserContext, licence_id: int, data: LicenceIn) -> ContractorLicence:
    lic = get_licence(db, ctx, licence_id)
    if not ctx.is_contractor:
        raise Forbidden("Licences are edited by contractor users.")
    if lic.approval_status not in (AS.DRAFT, AS.REJECTED):
        raise BusinessRuleViolation("Approved or submitted licences cannot be edited. Apply for renewal instead.")
    _validate(db, ctx, lic.contractor_id, data)
    _check_unique(db, data, lic.id)
    before = audit_service.snapshot(lic)
    for k, v in data.model_dump().items():
        setattr(lic, k, v)
    lic.updated_by = ctx.id
    db.flush()
    audit_service.log(db, ctx, "UPDATED", "licence", lic.id, f"Licence {lic.licence_number} updated",
                      audit_service.diff(before, audit_service.snapshot(lic)), contractor_id=lic.contractor_id)
    db.commit()
    return lic


def delete(db: Session, ctx: UserContext, licence_id: int) -> None:
    lic = get_licence(db, ctx, licence_id)
    if lic.approval_status != AS.DRAFT:
        raise BusinessRuleViolation("Only draft licences can be deleted.")
    lic.is_deleted = True
    lic.deleted_at = utcnow()
    audit_service.log(db, ctx, "DELETED", "licence", lic.id, f"Draft licence {lic.licence_number} deleted",
                      contractor_id=lic.contractor_id)
    db.commit()


def submit(db: Session, ctx: UserContext, licence_id: int) -> ContractorLicence:
    lic = get_licence(db, ctx, licence_id)
    if not ctx.is_contractor:
        raise Forbidden("Licences are submitted by contractor users.")
    if lic.approval_status not in (AS.DRAFT, AS.REJECTED):
        raise BusinessRuleViolation(f"Licence cannot be submitted in status {lic.approval_status}.")
    missing = document_service.missing_mandatory(db, DocumentEntity.LICENCE, lic.id)
    if missing:
        raise ValidationFailed("Upload the mandatory licence documents before submitting.",
                               details=[{"field": f"doc:{c.code}", "message": f"{c.name} is required"} for c in missing])
    lic.approval_status = AS.SUBMITTED
    lic.submitted_at = utcnow()
    audit_service.log(db, ctx, "SUBMITTED", "licence", lic.id, f"Licence {lic.licence_number} submitted",
                      contractor_id=lic.contractor_id)
    notification_service.notify(
        db, notification_service.clms_users_with(db, "licence:approve", [lic.unit_id]), Event.LICENCE_SUBMITTED,
        "Licence submitted for approval", f"{lic.contractor_name} submitted licence {lic.licence_number} "
        f"({lic.licence_type}) for {lic.unit_name}.", entity_type="licence", entity_id=lic.id,
        link=f"/licences/{lic.id}", contractor_id=lic.contractor_id)
    db.commit()
    return lic


def review(db: Session, ctx: UserContext, licence_id: int, approve: bool, remarks: str | None) -> ContractorLicence:
    ctx.require("licence:approve" if approve else "licence:reject")
    lic = get_licence(db, ctx, licence_id)
    if lic.approval_status != AS.SUBMITTED:
        raise BusinessRuleViolation(f"Only submitted licences can be reviewed (status {lic.approval_status}).")
    if not approve and not (remarks and remarks.strip()):
        raise ValidationFailed("Rejection remarks are required.", details=[{"field": "remarks", "message": "Required"}])
    lic.approval_status = AS.APPROVED if approve else AS.REJECTED
    lic.review_remarks = remarks
    if approve:
        lic.approved_at = utcnow()
        lic.approved_by = ctx.id
        document_service.approve_pending_for_entity(db, ctx, DocumentEntity.LICENCE, lic.id, "Approved with licence")
    action = "APPROVED" if approve else "REJECTED"
    audit_service.log(db, ctx, action, "licence", lic.id, f"Licence {lic.licence_number} {action.lower()}",
                      contractor_id=lic.contractor_id)
    notification_service.notify(
        db, notification_service.contractor_users(db, lic.contractor_id),
        Event.LICENCE_APPROVED if approve else Event.LICENCE_REJECTED, f"Licence {action.lower()}",
        f"Licence {lic.licence_number} was {action.lower()}." + (f" Remarks: {remarks}" if remarks else ""),
        severity="success" if approve else "error", entity_type="licence", entity_id=lic.id,
        link=f"/licences/{lic.id}", contractor_id=lic.contractor_id)
    db.commit()
    return lic


# ---------- renewals ----------
def renewal_prefill(db: Session, ctx: UserContext, licence_id: int) -> dict:
    lic = get_licence(db, ctx, licence_id)
    term = lic.expiry_date - lic.issue_date
    new_issue = lic.expiry_date + timedelta(days=1)
    return {
        "licence": to_out(db, lic),
        "suggested": {
            "new_licence_number": lic.licence_number, "new_issue_date": new_issue,
            "new_expiry_date": new_issue + term, "new_approved_manpower": lic.approved_manpower,
            "issuing_authority": lic.issuing_authority, "work_location": lic.work_location,
        },
    }


def _open_renewal(db: Session, licence_id: int) -> LicenceRenewal | None:
    return db.scalar(select(LicenceRenewal).where(LicenceRenewal.licence_id == licence_id,
                                                  LicenceRenewal.status.in_(OPEN_RENEWAL)))


def _validate_renewal(lic: ContractorLicence, data: RenewalIn) -> None:
    if data.new_expiry_date <= lic.expiry_date:
        raise ValidationFailed("The renewed expiry date must be later than the current expiry date.",
                               details=[{"field": "new_expiry_date", "message": "Must extend the current validity"}])


def apply_renewal(db: Session, ctx: UserContext, licence_id: int, data: RenewalIn) -> LicenceRenewal:
    lic = get_licence(db, ctx, licence_id)
    if not ctx.is_contractor:
        raise Forbidden("Renewals are applied for by contractor users.")
    if lic.approval_status != AS.APPROVED:
        raise BusinessRuleViolation("Only approved licences can be renewed.")
    if _open_renewal(db, lic.id):
        raise Conflict("A renewal application is already in progress for this licence.")
    _validate_renewal(lic, data)
    r = LicenceRenewal(
        licence_id=lic.id, contractor_id=lic.contractor_id, status=AS.DRAFT,
        previous_licence_number=lic.licence_number, previous_issue_date=lic.issue_date,
        previous_expiry_date=lic.expiry_date, previous_approved_manpower=lic.approved_manpower,
        created_by=ctx.id, **data.model_dump())
    db.add(r)
    db.flush()
    audit_service.log(db, ctx, "RENEWAL_CREATED", "licence", lic.id,
                      f"Renewal application #{r.id} started for {lic.licence_number}", contractor_id=lic.contractor_id)
    db.commit()
    return r


def get_renewal(db: Session, ctx: UserContext, renewal_id: int) -> LicenceRenewal:
    r = db.get(LicenceRenewal, renewal_id)
    if r is None:
        raise NotFound("Renewal application not found.")
    ctx.ensure_record(r.contractor_id, r.licence.unit_id)
    return r


def update_renewal(db: Session, ctx: UserContext, renewal_id: int, data: RenewalIn) -> LicenceRenewal:
    r = get_renewal(db, ctx, renewal_id)
    if not ctx.is_contractor or r.status not in (AS.DRAFT, AS.REJECTED):
        raise BusinessRuleViolation("Only draft or rejected renewal applications can be edited.")
    _validate_renewal(r.licence, data)
    for k, v in data.model_dump().items():
        setattr(r, k, v)
    if r.status == AS.REJECTED:
        if _open_renewal(db, r.licence_id):
            raise Conflict("Another renewal application is already in progress.")
        r.status = AS.DRAFT
    r.updated_by = ctx.id
    audit_service.log(db, ctx, "RENEWAL_UPDATED", "licence", r.licence_id, f"Renewal #{r.id} updated",
                      contractor_id=r.contractor_id)
    db.commit()
    return r


def submit_renewal(db: Session, ctx: UserContext, renewal_id: int) -> LicenceRenewal:
    r = get_renewal(db, ctx, renewal_id)
    if not ctx.is_contractor or r.status != AS.DRAFT:
        raise BusinessRuleViolation("Only draft renewal applications can be submitted.")
    missing = document_service.missing_mandatory(db, DocumentEntity.LICENCE_RENEWAL, r.id)
    if missing:
        raise ValidationFailed("Upload the renewed licence document before submitting.",
                               details=[{"field": f"doc:{c.code}", "message": f"{c.name} is required"} for c in missing])
    r.status = AS.SUBMITTED
    r.submitted_at = utcnow()
    lic = r.licence
    audit_service.log(db, ctx, "RENEWAL_SUBMITTED", "licence", lic.id, f"Renewal #{r.id} submitted",
                      contractor_id=r.contractor_id)
    notification_service.notify(
        db, notification_service.clms_users_with(db, "licence:approve", [lic.unit_id]), Event.RENEWAL_SUBMITTED,
        "Licence renewal submitted", f"{lic.contractor_name} applied to renew licence {lic.licence_number} "
        f"until {r.new_expiry_date:%d-%b-%Y}.", entity_type="licence", entity_id=lic.id,
        link=f"/licences/{lic.id}", contractor_id=r.contractor_id)
    db.commit()
    return r


def review_renewal(db: Session, ctx: UserContext, licence_id: int, renewal_id: int | None, approve: bool,
                   remarks: str | None) -> LicenceRenewal:
    ctx.require("licence:approve" if approve else "licence:reject")
    lic = get_licence(db, ctx, licence_id)
    r = db.get(LicenceRenewal, renewal_id) if renewal_id else _open_renewal(db, lic.id)
    if r is None or r.licence_id != lic.id:
        raise NotFound("Renewal application not found.")
    if r.status != AS.SUBMITTED:
        raise BusinessRuleViolation(f"Only submitted renewals can be reviewed (status {r.status}).")
    if not approve and not (remarks and remarks.strip()):
        raise ValidationFailed("Rejection remarks are required.", details=[{"field": "remarks", "message": "Required"}])
    r.status = AS.APPROVED if approve else AS.REJECTED
    r.review_remarks = remarks
    r.reviewed_at = utcnow()
    r.reviewed_by = ctx.id
    if approve:
        before = audit_service.snapshot(lic)
        lic.licence_number = r.new_licence_number
        lic.issue_date = r.new_issue_date
        lic.expiry_date = r.new_expiry_date
        lic.approved_manpower = r.new_approved_manpower
        if r.issuing_authority:
            lic.issuing_authority = r.issuing_authority
        if r.work_location:
            lic.work_location = r.work_location
        lic.renewal_count += 1
        lic.updated_by = ctx.id
        document_service.approve_pending_for_entity(db, ctx, DocumentEntity.LICENCE_RENEWAL, r.id,
                                                    "Approved with licence renewal")
        audit_service.log(db, ctx, "RENEWAL_APPROVED", "licence", lic.id,
                          f"Renewal #{r.id} approved; valid until {lic.expiry_date}",
                          audit_service.diff(before, audit_service.snapshot(lic)), contractor_id=lic.contractor_id)
    else:
        audit_service.log(db, ctx, "RENEWAL_REJECTED", "licence", lic.id, f"Renewal #{r.id} rejected: {remarks}",
                          contractor_id=lic.contractor_id)
    notification_service.notify(
        db, notification_service.contractor_users(db, lic.contractor_id),
        Event.RENEWAL_APPROVED if approve else Event.RENEWAL_REJECTED,
        f"Licence renewal {'approved' if approve else 'rejected'}",
        f"Renewal of licence {lic.licence_number} was {'approved' if approve else 'rejected'}."
        + (f" New validity: {lic.expiry_date:%d-%b-%Y}." if approve else "")
        + (f" Remarks: {remarks}" if remarks else ""),
        severity="success" if approve else "error", entity_type="licence", entity_id=lic.id,
        link=f"/licences/{lic.id}", contractor_id=lic.contractor_id)
    db.commit()
    return r


def renewals_stmt(ctx: UserContext, *, status=None, licence_id=None):
    stmt = select(LicenceRenewal).join(ContractorLicence, ContractorLicence.id == LicenceRenewal.licence_id)
    stmt = ctx.scope_contractor_column(stmt, LicenceRenewal.contractor_id, ContractorLicence.unit_id)
    if not ctx.is_contractor:
        stmt = stmt.where(LicenceRenewal.status != AS.DRAFT)
    if status:
        stmt = stmt.where(LicenceRenewal.status.in_(status.split(",")))
    if licence_id:
        stmt = stmt.where(LicenceRenewal.licence_id == licence_id)
    return stmt
