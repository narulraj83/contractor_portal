"""Central document management: validated upload, versioned resubmission, review,
authorised download, requirement checklists and expiry tracking."""

from __future__ import annotations

import hashlib
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext
from app.core.exceptions import BusinessRuleViolation, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.models import (
    Contractor,
    ContractorDocument,
    ContractorLicence,
    DocumentApproval,
    DocumentCategory,
    Employee,
    EmployeeDocument,
    LicenceRenewal,
    User,
    WorkOrder,
)
from app.models.enums import ContractorStatus, DocumentEntity, DocumentStatus
from app.services import audit_service, notification_service
from app.services.notification_service import Event
from app.services.settings_service import get_setting
from app.services.storage import get_storage
from app.utils.dates import days_until, validity
from app.utils.files import validate_upload

ACTIVE_STATUSES = (DocumentStatus.SUBMITTED, DocumentStatus.APPROVED)


# ---------- entity resolution ----------
def resolve_entity(db: Session, ctx: UserContext, entity_type: str, entity_id: int | None) -> tuple[int | None, int | None]:
    """Return (contractor_id, unit_id) of the record a document belongs to, enforcing access."""
    try:
        et = DocumentEntity(entity_type)
    except ValueError as exc:
        raise ValidationFailed("Unknown document entity type.") from exc
    contractor_id: int | None
    unit_id: int | None = None
    if et in (DocumentEntity.CONTRACTOR, DocumentEntity.STATUTORY):
        contractor_id = entity_id or ctx.contractor_id
        if not contractor_id or not db.get(Contractor, contractor_id):
            raise NotFound("Contractor not found.")
    elif et == DocumentEntity.LICENCE:
        lic = db.get(ContractorLicence, entity_id) if entity_id else None
        if lic is None or lic.is_deleted:
            raise NotFound("Licence not found.")
        contractor_id, unit_id = lic.contractor_id, lic.unit_id
    elif et == DocumentEntity.LICENCE_RENEWAL:
        ren = db.get(LicenceRenewal, entity_id) if entity_id else None
        if ren is None:
            raise NotFound("Renewal application not found.")
        contractor_id, unit_id = ren.contractor_id, ren.licence.unit_id
    elif et == DocumentEntity.WORK_ORDER:
        wo = db.get(WorkOrder, entity_id) if entity_id else None
        if wo is None or wo.is_deleted:
            raise NotFound("Work order not found.")
        contractor_id, unit_id = wo.contractor_id, wo.unit_id
    else:
        emp = db.get(Employee, entity_id) if entity_id else None
        if emp is None or emp.is_deleted:
            raise NotFound("Employee not found.")
        contractor_id, unit_id = emp.contractor_id, emp.unit_id
    if ctx.is_contractor:
        ctx.ensure_contractor(contractor_id)
    elif unit_id is not None:
        ctx.ensure_unit(unit_id)
    else:
        ctx.ensure_contractor(contractor_id)
    return contractor_id, unit_id


def _entity_key(entity_type: str, entity_id: int | None, contractor_id: int | None) -> int | None:
    if entity_type in (DocumentEntity.CONTRACTOR, DocumentEntity.STATUTORY):
        return contractor_id
    return entity_id


def to_out(doc: ContractorDocument, db: Session | None = None) -> dict:
    from app.schemas.document import DocumentOut

    data = DocumentOut.model_validate(doc).model_dump()
    if doc.expiry_date:
        warn = get_setting(db, "validity.expiring_window_days") if db is not None else 30
        data["expiry_status"] = validity(doc.expiry_date, warn)
        data["days_to_expiry"] = days_until(doc.expiry_date)
    return data


def get_category(db: Session, category_id: int | None = None, code: str | None = None) -> DocumentCategory:
    cat = None
    if category_id:
        cat = db.get(DocumentCategory, category_id)
    elif code:
        cat = db.scalar(select(DocumentCategory).where(DocumentCategory.code == code))
    if cat is None or not cat.is_active:
        raise ValidationFailed("Unknown or inactive document category.",
                               details=[{"field": "category", "message": "Select a valid category"}])
    return cat


def _validate_meta(cat: DocumentCategory, number: str | None, issue: date | None, expiry: date | None) -> None:
    errors = []
    if cat.requires_number and not (number and number.strip()):
        errors.append({"field": "document_number", "message": "Document number is required"})
    if cat.requires_expiry and not expiry:
        errors.append({"field": "expiry_date", "message": "Expiry date is required"})
    if issue and expiry and expiry <= issue:
        errors.append({"field": "expiry_date", "message": "Expiry date must be after the issue date"})
    if issue and issue > date.today():
        errors.append({"field": "issue_date", "message": "Issue date cannot be in the future"})
    if errors:
        raise ValidationFailed("Please correct the document details.", details=errors)


def _check_upload_permission(ctx: UserContext, entity_type: str) -> None:
    if ctx.is_contractor:
        ctx.require("document:create")
        return
    if entity_type == DocumentEntity.WORK_ORDER and ctx.has("work_order:edit"):
        return
    raise Forbidden("Only contractor users can upload this type of document.")


def _store(content: bytes, filename: str | None, cat: DocumentCategory) -> dict:
    max_mb = min(cat.max_size_mb or get_settings().max_upload_mb, get_settings().max_upload_mb)
    name, ext, ctype = validate_upload(filename, content, max_mb, cat.allowed_extensions)
    key = get_storage().save(content, ext)
    return {"storage_key": key, "original_filename": name, "content_type": ctype,
            "file_size": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def _find_duplicate(db: Session, contractor_id: int | None, sha: str, exclude_id: int | None = None) -> int | None:
    stmt = select(ContractorDocument.id).where(
        ContractorDocument.sha256 == sha, ContractorDocument.is_deleted.is_(False),
        ContractorDocument.contractor_id == contractor_id,
    )
    if exclude_id:
        stmt = stmt.where(ContractorDocument.id != exclude_id)
    return db.scalar(stmt.limit(1))


def _notify_reviewers(db: Session, doc: ContractorDocument) -> None:
    if doc.contractor_id is None:
        return
    contractor = db.get(Contractor, doc.contractor_id)
    if contractor is None or contractor.status in (ContractorStatus.DRAFT, ContractorStatus.REJECTED):
        return  # reviewed together with the registration
    units = [doc.unit_id] if doc.unit_id else notification_service.contractor_unit_ids(db, doc.contractor_id)
    notification_service.notify(
        db, notification_service.clms_users_with(db, "document:approve", units), Event.DOCUMENT_SUBMITTED,
        "Document submitted for review",
        f"{contractor.name} submitted '{doc.category.name}' (v{doc.version}) for review.",
        entity_type="document", entity_id=doc.id, link=f"/documents?id={doc.id}",
        contractor_id=doc.contractor_id,
    )


def upload(
    db: Session, ctx: UserContext, *, content: bytes, filename: str | None, category_id: int | None,
    category_code: str | None, entity_type: str, entity_id: int | None, title: str | None = None,
    document_number: str | None = None, issue_date: date | None = None, expiry_date: date | None = None,
    commit: bool = True,
) -> dict:
    _check_upload_permission(ctx, entity_type)
    cat = get_category(db, category_id, category_code)
    if cat.entity_type != entity_type:
        raise ValidationFailed(f"'{cat.name}' documents cannot be attached to {entity_type.lower()} records.")
    contractor_id, unit_id = resolve_entity(db, ctx, entity_type, entity_id)
    _validate_meta(cat, document_number, issue_date, expiry_date)
    stored = _store(content, filename, cat)
    dup = _find_duplicate(db, contractor_id, stored["sha256"])
    doc = ContractorDocument(
        contractor_id=contractor_id, category_id=cat.id, entity_type=entity_type,
        entity_id=_entity_key(entity_type, entity_id, contractor_id), unit_id=unit_id,
        title=title, document_number=(document_number or "").strip() or None, issue_date=issue_date,
        expiry_date=expiry_date, version=1, status=DocumentStatus.SUBMITTED, created_by=ctx.id,
        **stored,
    )
    db.add(doc)
    db.flush()
    doc.root_document_id = doc.id
    db.add(DocumentApproval(document_id=doc.id, action="SUBMITTED", acted_by=ctx.id, acted_at=utcnow()))
    if entity_type == DocumentEntity.EMPLOYEE:
        db.add(EmployeeDocument(employee_id=entity_id, document_id=doc.id, linked_at=utcnow()))
    audit_service.log(db, ctx, "UPLOADED", "document", doc.id,
                      f"{cat.name} uploaded ({doc.original_filename})", contractor_id=contractor_id)
    _notify_reviewers(db, doc)
    if commit:
        db.commit()
    out = to_out(doc, db)
    out["duplicate_of"] = dup
    return out


def get_document(db: Session, ctx: UserContext, doc_id: int) -> ContractorDocument:
    doc = db.get(ContractorDocument, doc_id)
    if doc is None or doc.is_deleted:
        raise NotFound("Document not found.")
    if ctx.is_contractor:
        ctx.ensure_contractor(doc.contractor_id)
    elif doc.unit_id is not None:
        ctx.ensure_unit(doc.unit_id)
    elif doc.contractor_id is not None:
        ctx.ensure_contractor(doc.contractor_id)
    return doc


def resubmit(
    db: Session, ctx: UserContext, doc_id: int, *, content: bytes, filename: str | None,
    document_number: str | None, issue_date: date | None, expiry_date: date | None, title: str | None,
) -> dict:
    old = get_document(db, ctx, doc_id)
    _check_upload_permission(ctx, old.entity_type)
    if not old.is_current:
        raise BusinessRuleViolation("Only the latest version of a document can be replaced.")
    cat = old.category
    number = document_number if document_number is not None else old.document_number
    issue = issue_date if issue_date is not None else old.issue_date
    expiry = expiry_date if expiry_date is not None else old.expiry_date
    _validate_meta(cat, number, issue, expiry)
    stored = _store(content, filename, cat)
    dup = _find_duplicate(db, old.contractor_id, stored["sha256"], exclude_id=old.id)
    old.is_current = False
    old.status = DocumentStatus.SUPERSEDED if old.status != DocumentStatus.REJECTED else old.status
    new = ContractorDocument(
        contractor_id=old.contractor_id, category_id=old.category_id, entity_type=old.entity_type,
        entity_id=old.entity_id, unit_id=old.unit_id, title=title or old.title, document_number=number,
        issue_date=issue, expiry_date=expiry, version=old.version + 1,
        root_document_id=old.root_document_id or old.id, previous_version_id=old.id,
        status=DocumentStatus.SUBMITTED, created_by=ctx.id, **stored,
    )
    db.add(new)
    db.flush()
    db.add(DocumentApproval(document_id=new.id, action="RESUBMITTED", acted_by=ctx.id, acted_at=utcnow(),
                            remarks=f"Replaces version {old.version}"))
    if new.entity_type == DocumentEntity.EMPLOYEE and new.entity_id:
        db.add(EmployeeDocument(employee_id=new.entity_id, document_id=new.id, linked_at=utcnow()))
    audit_service.log(db, ctx, "RESUBMITTED", "document", new.id,
                      f"{cat.name} v{new.version} uploaded", contractor_id=new.contractor_id)
    _notify_reviewers(db, new)
    db.commit()
    out = to_out(new, db)
    out["duplicate_of"] = dup
    return out


def review(db: Session, ctx: UserContext, doc_id: int, approve: bool, remarks: str | None,
           commit: bool = True, notify: bool = True) -> ContractorDocument:
    ctx.require("document:approve" if approve else "document:reject")
    if ctx.is_contractor:
        raise Forbidden("Contractor users cannot review documents.")
    doc = get_document(db, ctx, doc_id)
    if not doc.is_current or doc.status != DocumentStatus.SUBMITTED:
        raise BusinessRuleViolation(f"Only submitted documents can be reviewed (current status: {doc.status}).")
    if not approve and not (remarks and remarks.strip()):
        raise ValidationFailed("Rejection remarks are required.", details=[{"field": "remarks", "message": "Required"}])
    doc.status = DocumentStatus.APPROVED if approve else DocumentStatus.REJECTED
    doc.review_remarks = remarks
    doc.reviewed_at = utcnow()
    doc.reviewed_by = ctx.id
    action = "APPROVED" if approve else "REJECTED"
    db.add(DocumentApproval(document_id=doc.id, action=action, remarks=remarks, acted_by=ctx.id, acted_at=utcnow()))
    audit_service.log(db, ctx, action, "document", doc.id, f"{doc.category.name} v{doc.version} {action.lower()}",
                      contractor_id=doc.contractor_id)
    if notify and doc.contractor_id:
        notification_service.notify(
            db, notification_service.contractor_users(db, doc.contractor_id),
            Event.DOCUMENT_APPROVED if approve else Event.DOCUMENT_REJECTED,
            f"Document {action.lower()}: {doc.category.name}",
            f"Your document '{doc.category.name}' (v{doc.version}) was {action.lower()}."
            + (f" Remarks: {remarks}" if remarks else ""),
            severity="success" if approve else "error", entity_type="document", entity_id=doc.id,
            link=f"/documents?id={doc.id}", contractor_id=doc.contractor_id,
        )
    if commit:
        db.commit()
    return doc


def delete(db: Session, ctx: UserContext, doc_id: int) -> None:
    ctx.require("document:delete")
    doc = get_document(db, ctx, doc_id)
    # Only the side that uploaded a document may withdraw it: a contractor can't delete a
    # work-order copy uploaded by CLMS, even while it is still awaiting review.
    uploader = db.get(User, doc.created_by) if doc.created_by else None
    if not ctx.is_contractor or uploader is None or uploader.contractor_id != ctx.contractor_id:
        raise Forbidden("You can delete only documents uploaded by your organisation.")
    if doc.status != DocumentStatus.SUBMITTED:
        raise BusinessRuleViolation("Only documents awaiting review can be deleted.")
    doc.is_deleted = True
    doc.deleted_at = utcnow()
    doc.is_current = False
    if doc.previous_version_id:
        prev = db.get(ContractorDocument, doc.previous_version_id)
        if prev:
            prev.is_current = True
            if prev.status == DocumentStatus.SUPERSEDED:
                prev.status = DocumentStatus.APPROVED if prev.reviewed_at else DocumentStatus.SUBMITTED
    audit_service.log(db, ctx, "DELETED", "document", doc.id, f"{doc.category.name} deleted",
                      contractor_id=doc.contractor_id)
    db.commit()


def list_stmt(ctx: UserContext, *, entity_type=None, entity_id=None, category_id=None, status=None,
              contractor_id=None, unit_id=None, current_only=True, expiring_within=None, search=None,
              group_name=None):
    stmt = select(ContractorDocument).where(ContractorDocument.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, ContractorDocument.contractor_id)
    if not ctx.is_contractor and ctx.allowed_unit_ids is not None:
        stmt = stmt.where(or_(ContractorDocument.unit_id.is_(None),
                              ContractorDocument.unit_id.in_(ctx.allowed_unit_ids or {-1})))
    if current_only:
        stmt = stmt.where(ContractorDocument.is_current.is_(True))
    if entity_type:
        stmt = stmt.where(ContractorDocument.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(ContractorDocument.entity_id == entity_id)
    if category_id:
        stmt = stmt.where(ContractorDocument.category_id == category_id)
    if group_name:
        stmt = stmt.join(DocumentCategory).where(DocumentCategory.group_name == group_name)
    if status:
        stmt = stmt.where(ContractorDocument.status.in_(status.split(",")))
    if contractor_id:
        stmt = stmt.where(ContractorDocument.contractor_id == contractor_id)
    if unit_id:
        stmt = stmt.where(ContractorDocument.unit_id == unit_id)
    if expiring_within is not None:
        from datetime import timedelta

        from app.utils.dates import today
        stmt = stmt.where(ContractorDocument.expiry_date.is_not(None),
                          ContractorDocument.expiry_date <= today() + timedelta(days=expiring_within))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(ContractorDocument.original_filename.ilike(like),
                              ContractorDocument.document_number.ilike(like),
                              ContractorDocument.title.ilike(like)))
    return stmt


def versions(db: Session, ctx: UserContext, doc_id: int) -> list[ContractorDocument]:
    doc = get_document(db, ctx, doc_id)
    root = doc.root_document_id or doc.id
    return list(db.scalars(
        select(ContractorDocument).where(
            or_(ContractorDocument.root_document_id == root, ContractorDocument.id == root),
            ContractorDocument.is_deleted.is_(False),
        ).order_by(ContractorDocument.version.desc())
    ))


def history(db: Session, ctx: UserContext, doc_id: int) -> list[dict]:
    chain = versions(db, ctx, doc_id)
    ids = [d.id for d in chain]
    rows = list(db.scalars(select(DocumentApproval).where(DocumentApproval.document_id.in_(ids))
                           .order_by(DocumentApproval.acted_at.desc(), DocumentApproval.id.desc())))
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({r.acted_by for r in rows if r.acted_by})))}
    ver = {d.id: d.version for d in chain}
    return [{"id": r.id, "document_id": r.document_id, "version": ver.get(r.document_id), "action": r.action,
             "remarks": r.remarks, "acted_by": r.acted_by, "acted_by_name": names.get(r.acted_by),
             "acted_at": r.acted_at} for r in rows]


def requirements(db: Session, ctx: UserContext, entity_type: str, entity_id: int | None) -> list[dict]:
    """Checklist of categories for an entity with the current document (if any) per category."""
    contractor_id, _ = resolve_entity(db, ctx, entity_type, entity_id)
    key = _entity_key(entity_type, entity_id, contractor_id)
    cats = list(db.scalars(select(DocumentCategory).where(
        DocumentCategory.entity_type == entity_type, DocumentCategory.is_active.is_(True)
    ).order_by(DocumentCategory.sort_order)))
    docs = list(db.scalars(select(ContractorDocument).where(
        ContractorDocument.entity_type == entity_type, ContractorDocument.entity_id == key,
        ContractorDocument.is_current.is_(True), ContractorDocument.is_deleted.is_(False),
    ).order_by(ContractorDocument.id.desc())))
    by_cat: dict[int, ContractorDocument] = {}
    for d in docs:
        by_cat.setdefault(d.category_id, d)
    return [{
        "category_id": c.id, "code": c.code, "name": c.name, "is_mandatory": c.is_mandatory,
        "requires_expiry": c.requires_expiry, "requires_number": c.requires_number,
        "allowed_extensions": c.allowed_extensions,
        "document": to_out(by_cat[c.id], db) if c.id in by_cat else None,
    } for c in cats]


def missing_mandatory(db: Session, entity_type: str, entity_key: int | None) -> list[DocumentCategory]:
    cats = list(db.scalars(select(DocumentCategory).where(
        DocumentCategory.entity_type == entity_type, DocumentCategory.is_mandatory.is_(True),
        DocumentCategory.is_active.is_(True))))
    present = set(db.scalars(select(ContractorDocument.category_id).where(
        ContractorDocument.entity_type == entity_type, ContractorDocument.entity_id == entity_key,
        ContractorDocument.is_current.is_(True), ContractorDocument.is_deleted.is_(False),
        ContractorDocument.status.in_(ACTIVE_STATUSES))))
    return [c for c in cats if c.id not in present]


def approve_pending_for_entity(db: Session, ctx: UserContext, entity_type: str, entity_key: int | None,
                               remarks: str) -> int:
    docs = list(db.scalars(select(ContractorDocument).where(
        ContractorDocument.entity_type == entity_type, ContractorDocument.entity_id == entity_key,
        ContractorDocument.is_current.is_(True), ContractorDocument.is_deleted.is_(False),
        ContractorDocument.status == DocumentStatus.SUBMITTED)))
    for d in docs:
        d.status = DocumentStatus.APPROVED
        d.review_remarks = remarks
        d.reviewed_at = utcnow()
        d.reviewed_by = ctx.id
        db.add(DocumentApproval(document_id=d.id, action="APPROVED", remarks=remarks, acted_by=ctx.id,
                                acted_at=utcnow()))
    return len(docs)
