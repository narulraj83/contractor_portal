"""Contractor registration and approval workflow:
DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED | REJECTED → ACTIVE ⇄ INACTIVE (REJECTED → resubmit)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.core.exceptions import BusinessRuleViolation, Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import mask_value, utcnow
from app.models import (
    Contractor,
    ContractorApproval,
    ContractorClientMapping,
    ContractorContact,
    LegalEntity,
    Unit,
    User,
)
from app.models.enums import ContractorStatus as CS
from app.models.enums import DocumentEntity
from app.schemas.contractor import ContractorIn, ContractorOut, MappingOut
from app.services import audit_service, document_service, lookup_service, notification_service
from app.services.auth_service import finalize_reference, new_reference_placeholder
from app.services.notification_service import Event
from app.services.settings_service import get_setting

CONTRACTOR_EDITABLE = {CS.DRAFT, CS.REJECTED}
TRANSITIONS: dict[str, set[str]] = {
    "submit": {CS.DRAFT, CS.REJECTED},
    "start_review": {CS.SUBMITTED},
    "approve": {CS.SUBMITTED, CS.UNDER_REVIEW},
    "reject": {CS.SUBMITTED, CS.UNDER_REVIEW},
    "activate": {CS.APPROVED, CS.INACTIVE},
    "deactivate": {CS.ACTIVE},
}
FIELD_LABELS = {
    "name": "Contractor name", "company_type": "Company type", "registration_number": "Company registration number",
    "pan": "PAN", "gstin": "GSTIN", "registered_address": "Registered address",
    "communication_address": "Communication address", "state": "State", "district": "District",
    "pin_code": "PIN code", "bank_name": "Bank name", "bank_branch": "Branch", "account_holder": "Account holder",
    "account_number": "Account number", "ifsc_code": "IFSC code",
}
SECTIONS = {
    "Company": ["name", "company_type", "registration_number", "pan", "gstin", "registered_address",
                "communication_address", "state", "district", "pin_code"],
    "Bank": ["bank_name", "bank_branch", "account_holder", "account_number", "ifsc_code"],
}


# ---------- reads ----------
def get_contractor(db: Session, ctx: UserContext, contractor_id: int) -> Contractor:
    c = db.get(Contractor, contractor_id)
    if c is None or c.is_deleted:
        raise NotFound("Contractor not found.")
    ctx.ensure_contractor(c.id)
    if not ctx.is_contractor and c.status == CS.DRAFT and not ctx.has("contractor:edit"):
        raise NotFound("Contractor not found.")
    return c


def to_out(c: Contractor, ctx: UserContext) -> dict:
    data = ContractorOut.model_validate(c).model_dump()
    if not ctx.has("contractor:view_sensitive"):
        data["account_number"] = mask_value(c.account_number)
    data["editable"] = (ctx.is_contractor and ctx.has("contractor:edit") and c.status in CONTRACTOR_EDITABLE) or (
        not ctx.is_contractor and ctx.has("contractor:edit")
    )
    data["mappings"] = [MappingOut.model_validate(m).model_dump() for m in c.mappings]
    return data


def list_stmt(ctx: UserContext, *, status=None, client_id=None, legal_entity_id=None, unit_id=None,
              date_from=None, date_to=None, search=None):
    stmt = select(Contractor).where(Contractor.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, Contractor.id)
    if not ctx.is_contractor and not status:
        stmt = stmt.where(Contractor.status != CS.DRAFT)
    if status:
        stmt = stmt.where(Contractor.status.in_(status.split(",")))
    if client_id or legal_entity_id or unit_id:
        sub = select(ContractorClientMapping.contractor_id)
        if client_id:
            sub = sub.where(ContractorClientMapping.client_id == client_id)
        if legal_entity_id:
            sub = sub.where(ContractorClientMapping.legal_entity_id == legal_entity_id)
        if unit_id:
            sub = sub.where(ContractorClientMapping.unit_id == unit_id)
        stmt = stmt.where(Contractor.id.in_(sub))
    if date_from:
        stmt = stmt.where(func.date(Contractor.submitted_at) >= date_from)
    if date_to:
        stmt = stmt.where(func.date(Contractor.submitted_at) <= date_to)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(Contractor.name.ilike(like), Contractor.reference_no.ilike(like),
                              Contractor.pan.ilike(like), Contractor.gstin.ilike(like)))
    return stmt


def list_item(c: Contractor) -> dict:
    primary = next((x for x in c.contacts if x.is_primary), c.contacts[0] if c.contacts else None)
    return {
        **{k: getattr(c, k) for k in ("id", "reference_no", "external_code", "name", "company_type", "pan", "gstin",
                                      "state", "status", "submitted_at", "approved_at", "created_at")},
        "contact_person": primary.contact_person if primary else None,
        "contact_mobile": primary.mobile if primary else None,
        "contact_email": primary.email if primary else None,
        "units": [m.unit_name for m in c.mappings if m.unit_name],
    }


# ---------- validation ----------
def _check_duplicates(db: Session, c: Contractor) -> None:
    fields = get_setting(db, "contractor.duplicate_check_fields") or []
    errors = []
    for f in fields:
        val = getattr(c, f, None)
        if not val:
            continue
        clash = db.scalar(select(Contractor).where(
            func.upper(getattr(Contractor, f)) == val.upper(), Contractor.id != c.id,
            Contractor.is_deleted.is_(False), Contractor.status != CS.DRAFT,
        ).limit(1))
        if clash:
            errors.append({"field": f, "message": f"{FIELD_LABELS[f]} is already registered ({clash.reference_no})"})
    if errors:
        raise Conflict("A contractor with the same identifiers is already registered.", details=errors)


def _validate_mappings(db: Session, mappings) -> list[ContractorClientMapping]:
    out, seen = [], set()
    for m in mappings:
        unit = db.get(Unit, m.unit_id)
        le = db.get(LegalEntity, m.legal_entity_id)
        if not unit or not le or unit.legal_entity_id != le.id or le.client_id != m.client_id:
            raise ValidationFailed("Client, legal entity and unit do not match.",
                                   details=[{"field": "mappings", "message": "Invalid client / unit combination"}])
        if not unit.is_active:
            raise ValidationFailed(f"Unit {unit.name} is inactive.")
        if m.unit_id in seen:
            raise ValidationFailed("The same unit is mapped twice.", details=[{"field": "mappings", "message": "Duplicate unit"}])
        seen.add(m.unit_id)
        out.append(m)
    return out


def completeness(db: Session, c: Contractor) -> dict:
    items = []
    for section, fields in SECTIONS.items():
        for f in fields:
            items.append({"key": f, "label": FIELD_LABELS[f], "ok": bool(getattr(c, f)), "section": section})
    primary = c.contacts[0] if c.contacts else None
    items.append({"key": "contact", "label": "Primary contact (person, mobile, email)",
                  "ok": bool(primary and primary.contact_person and primary.mobile and primary.email),
                  "section": "Contact"})
    items.append({"key": "mappings", "label": "At least one client / unit mapping", "ok": bool(c.mappings),
                  "section": "Client Mapping"})
    missing = {cat.code for cat in document_service.missing_mandatory(db, DocumentEntity.CONTRACTOR, c.id)}
    from app.models import DocumentCategory
    for cat in db.scalars(select(DocumentCategory).where(
            DocumentCategory.entity_type == DocumentEntity.CONTRACTOR, DocumentCategory.is_mandatory.is_(True),
            DocumentCategory.is_active.is_(True)).order_by(DocumentCategory.sort_order)):
        items.append({"key": f"doc:{cat.code}", "label": cat.name, "ok": cat.code not in missing, "section": "Documents"})
    return {"complete": all(i["ok"] for i in items), "items": items}


# ---------- writes ----------
def _record(db: Session, ctx: UserContext, c: Contractor, action: str, to_status: str, remarks: str | None) -> None:
    db.add(ContractorApproval(contractor_id=c.id, action=action, from_status=c.status, to_status=to_status,
                              remarks=remarks, acted_by=ctx.id, acted_at=utcnow()))
    audit_service.log(db, ctx, action, "contractor", c.id, f"{c.name}: {c.status} → {to_status}"
                      + (f" ({remarks})" if remarks else ""), {"status": {"old": c.status, "new": to_status}},
                      contractor_id=c.id)
    c.status = to_status
    c.updated_by = ctx.id


def _apply(db: Session, c: Contractor, data: ContractorIn) -> None:
    for f in FIELD_LABELS:
        if f == "account_number" and data.account_number is None:
            continue  # keep stored (masked on read) value
        setattr(c, f, getattr(data, f))
    if data.contact is not None:
        primary = next((x for x in c.contacts if x.is_primary), None)
        if primary is None:
            primary = ContractorContact(is_primary=True)
            c.contacts.append(primary)
        for k, val in data.contact.model_dump().items():
            setattr(primary, k, str(val) if k == "email" and val else val)
    mappings = _validate_mappings(db, data.mappings)
    existing = {m.unit_id: m for m in c.mappings}
    wanted = {m.unit_id for m in mappings}
    for unit_id, m in list(existing.items()):
        if unit_id not in wanted:
            c.mappings.remove(m)
    for m in mappings:
        row = existing.get(m.unit_id)
        if row is None:
            c.mappings.append(ContractorClientMapping(**m.model_dump()))
        else:
            row.client_id, row.legal_entity_id = m.client_id, m.legal_entity_id
            row.contractor_category, row.service_type = m.contractor_category, m.service_type


def create(db: Session, ctx: UserContext, data: ContractorIn) -> Contractor:
    if not ctx.is_contractor:
        raise Forbidden("Contractor registrations are created by contractor users.")
    if ctx.contractor_id:
        raise Conflict("Your account already has a contractor registration.")
    data = data.model_copy(update={"state": lookup_service.ensure_state(db, data.state)})
    c = Contractor(reference_no=new_reference_placeholder(), name=data.name, status=CS.DRAFT, created_by=ctx.id)
    db.add(c)
    db.flush()
    finalize_reference(c)
    _apply(db, c, data)
    ctx.user.contractor_id = c.id
    audit_service.log(db, ctx, "CREATED", "contractor", c.id, f"Draft registration {c.reference_no}", contractor_id=c.id)
    db.commit()
    return c


def update(db: Session, ctx: UserContext, contractor_id: int, data: ContractorIn) -> Contractor:
    c = get_contractor(db, ctx, contractor_id)
    if ctx.is_contractor and c.status not in CONTRACTOR_EDITABLE:
        raise BusinessRuleViolation(f"The registration cannot be edited in status {c.status}.")
    data = data.model_copy(update={"state": lookup_service.ensure_state(db, data.state, c.state)})
    before = audit_service.snapshot(c)
    _apply(db, c, data)
    if c.status != CS.DRAFT:
        _check_duplicates(db, c)
    c.updated_by = ctx.id
    db.flush()
    audit_service.log(db, ctx, "UPDATED", "contractor", c.id, f"Registration {c.reference_no} updated",
                      audit_service.diff(before, audit_service.snapshot(c)), contractor_id=c.id)
    db.commit()
    return c


def _transition(db: Session, ctx: UserContext, contractor_id: int, action: str) -> Contractor:
    c = get_contractor(db, ctx, contractor_id)
    if c.status not in TRANSITIONS[action]:
        raise BusinessRuleViolation(f"Cannot {action.replace('_', ' ')} a registration in status {c.status}.")
    return c


def submit(db: Session, ctx: UserContext, contractor_id: int) -> Contractor:
    c = _transition(db, ctx, contractor_id, "submit")
    if not ctx.is_contractor:
        raise Forbidden("Only the contractor can submit the registration.")
    check = completeness(db, c)
    if not check["complete"]:
        raise ValidationFailed("Registration is incomplete.",
                               details=[{"field": i["key"], "message": f"{i['label']} is required"}
                                        for i in check["items"] if not i["ok"]])
    _check_duplicates(db, c)
    action = "RESUBMITTED" if c.status == CS.REJECTED else "SUBMITTED"
    _record(db, ctx, c, action, CS.SUBMITTED, None)
    c.submitted_at = utcnow()
    units = [m.unit_id for m in c.mappings]
    notification_service.notify(
        db, notification_service.clms_users_with(db, "contractor:approve", units), Event.CONTRACTOR_SUBMITTED,
        "Contractor registration submitted",
        f"{c.name} ({c.reference_no}) submitted a registration for review.",
        entity_type="contractor", entity_id=c.id, link=f"/admin/contractors/{c.id}", contractor_id=c.id,
    )
    notification_service.notify(
        db, notification_service.contractor_users(db, c.id), Event.CONTRACTOR_SUBMITTED,
        "Registration submitted", f"Your registration {c.reference_no} was submitted and is awaiting review.",
        severity="success", entity_type="contractor", entity_id=c.id, link="/registration", contractor_id=c.id,
    )
    db.commit()
    return c


def start_review(db: Session, ctx: UserContext, contractor_id: int) -> Contractor:
    ctx.require("contractor:approve")
    c = _transition(db, ctx, contractor_id, "start_review")
    _record(db, ctx, c, "REVIEW_STARTED", CS.UNDER_REVIEW, None)
    db.commit()
    return c


def approve(db: Session, ctx: UserContext, contractor_id: int, remarks: str | None, activate: bool = False) -> Contractor:
    ctx.require("contractor:approve")
    c = _transition(db, ctx, contractor_id, "approve")
    _check_duplicates(db, c)
    _record(db, ctx, c, "APPROVED", CS.APPROVED, remarks)
    c.approved_at = utcnow()
    c.approved_by = ctx.id
    c.last_remarks = remarks
    n = document_service.approve_pending_for_entity(db, ctx, DocumentEntity.CONTRACTOR, c.id,
                                                    "Approved with contractor registration")
    if activate and ctx.has("contractor:activate"):
        _record(db, ctx, c, "ACTIVATED", CS.ACTIVE, None)
    notification_service.notify(
        db, notification_service.contractor_users(db, c.id), Event.CONTRACTOR_APPROVED,
        "Registration approved",
        f"Your registration {c.reference_no} was approved." + (f" Remarks: {remarks}" if remarks else "")
        + ("" if c.status == CS.ACTIVE else " It will be activated by the CLMS administrator."),
        severity="success", entity_type="contractor", entity_id=c.id, link="/registration", contractor_id=c.id,
    )
    audit_service.log(db, ctx, "DOCUMENTS_APPROVED", "contractor", c.id, f"{n} registration document(s) approved",
                      contractor_id=c.id)
    db.commit()
    return c


def reject(db: Session, ctx: UserContext, contractor_id: int, remarks: str) -> Contractor:
    ctx.require("contractor:reject")
    c = _transition(db, ctx, contractor_id, "reject")
    _record(db, ctx, c, "REJECTED", CS.REJECTED, remarks)
    c.last_remarks = remarks
    notification_service.notify(
        db, notification_service.contractor_users(db, c.id), Event.CONTRACTOR_REJECTED,
        "Registration rejected", f"Your registration {c.reference_no} was rejected. Remarks: {remarks}. "
        "Please correct the details and resubmit.",
        severity="error", entity_type="contractor", entity_id=c.id, link="/registration", contractor_id=c.id,
    )
    db.commit()
    return c


def set_active(db: Session, ctx: UserContext, contractor_id: int, active: bool, remarks: str | None) -> Contractor:
    ctx.require("contractor:activate")
    c = _transition(db, ctx, contractor_id, "activate" if active else "deactivate")
    _record(db, ctx, c, "ACTIVATED" if active else "DEACTIVATED", CS.ACTIVE if active else CS.INACTIVE, remarks)
    notification_service.notify(
        db, notification_service.contractor_users(db, c.id), Event.CONTRACTOR_STATUS,
        "Contractor activated" if active else "Contractor deactivated",
        f"Your contractor account {c.reference_no} is now {'active' if active else 'inactive'}."
        + (f" Remarks: {remarks}" if remarks else ""),
        severity="success" if active else "warning", entity_type="contractor", entity_id=c.id,
        link="/registration", contractor_id=c.id,
    )
    db.commit()
    return c


def history(db: Session, ctx: UserContext, contractor_id: int) -> list[dict]:
    c = get_contractor(db, ctx, contractor_id)
    rows = list(db.scalars(select(ContractorApproval).where(ContractorApproval.contractor_id == c.id)
                           .order_by(ContractorApproval.acted_at.desc(), ContractorApproval.id.desc())))
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({r.acted_by for r in rows if r.acted_by})))}
    return [{"id": r.id, "action": r.action, "from_status": r.from_status, "to_status": r.to_status,
             "remarks": r.remarks, "acted_by": r.acted_by, "acted_by_name": names.get(r.acted_by),
             "acted_at": r.acted_at} for r in rows]


def require_active(db: Session, contractor_id: int | None) -> Contractor:
    c = db.get(Contractor, contractor_id) if contractor_id else None
    if c is None or c.status != CS.ACTIVE:
        raise BusinessRuleViolation("This action is available only for active contractors.")
    return c
