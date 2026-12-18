"""AI-ready services: provider registry, document text extraction, verification and the
rule-based compliance assistant. None of the core workflows depend on this package."""

from __future__ import annotations

import io
import logging
from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext
from app.core.exceptions import ValidationFailed
from app.models import Contractor, ContractorDocument, ContractorLicence, Employee, WorkOrder
from app.models.enums import ApprovalStatus, DocumentEntity, DocumentStatus, EmployeeStatus, WorkOrderStatus
from app.services import document_service
from app.services.ai.base import AIProvider
from app.services.ai.rules_provider import NoneProvider, RulesProvider
from app.services.storage import get_storage
from app.utils.dates import today

log = logging.getLogger(__name__)
PROVIDERS: dict[str, type[AIProvider]] = {"none": NoneProvider, "rules": RulesProvider}


def provider() -> AIProvider:
    return PROVIDERS.get(get_settings().ai_provider.lower(), NoneProvider)()


def status() -> dict:
    p = provider()
    return {"provider": p.name, "available": p.available,
            "features": {"licence_extraction": p.available, "employee_extraction": p.available,
                         "document_verification": True, "compliance_assistant": True}}


def document_text(doc: ContractorDocument, max_pages: int = 5) -> str:
    if doc.content_type != "application/pdf":
        return ""
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(get_storage().path(doc.storage_key).read_bytes()))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:max_pages])
    except Exception:  # pragma: no cover - malformed PDFs
        log.warning("Text extraction failed for document %s", doc.id)
        return ""


def extract(db: Session, ctx: UserContext, document_id: int, kind: str) -> dict:
    doc = document_service.get_document(db, ctx, document_id)
    p = provider()
    text = document_text(doc) if p.available else ""
    result = p.extract_licence(text) if kind == "licence" else p.extract_employee(text)
    if doc.content_type != "application/pdf" and p.available:
        result.warnings.append("Only text-based PDF files can be read by the local provider.")
    return {"document_id": doc.id, **asdict(result)}


def verify_document(db: Session, ctx: UserContext, document_id: int, expected: dict) -> dict:
    """Flag missing information, form/document inconsistencies and potential duplicates."""
    doc = document_service.get_document(db, ctx, document_id)
    issues: list[dict] = []
    cat = doc.category
    if cat.requires_number and not doc.document_number:
        issues.append({"severity": "error", "code": "missing_number", "message": "Document number is missing."})
    if cat.requires_expiry and not doc.expiry_date:
        issues.append({"severity": "error", "code": "missing_expiry", "message": "Expiry date is missing."})
    if doc.expiry_date and doc.expiry_date < today():
        issues.append({"severity": "error", "code": "expired", "message": f"Document expired on {doc.expiry_date:%d-%m-%Y}."})
    dups = list(db.scalars(select(ContractorDocument).where(
        ContractorDocument.sha256 == doc.sha256, ContractorDocument.id != doc.id,
        ContractorDocument.is_deleted.is_(False))))
    for d in dups:
        same = d.contractor_id == doc.contractor_id
        issues.append({"severity": "warning" if same else "error", "code": "duplicate_file",
                       "message": f"Identical file already uploaded as '{d.category.name}' (document #{d.id})"
                       + ("" if same else " by another contractor") + "."})
    exp_number = (expected or {}).get("document_number")
    if exp_number and doc.document_number and exp_number.strip().upper() != doc.document_number.strip().upper():
        issues.append({"severity": "warning", "code": "number_mismatch",
                       "message": f"Form value '{exp_number}' differs from document number '{doc.document_number}'."})
    text = document_text(doc).upper()
    if text:
        for key in ("document_number", "licence_number", "pan", "gstin"):
            val = (expected or {}).get(key) or (doc.document_number if key == "document_number" else None)
            if val and str(val).upper() not in text:
                issues.append({"severity": "warning", "code": f"{key}_not_found",
                               "message": f"'{val}' was not found in the document text."})
    return {"document_id": doc.id, "issues": issues, "ok": not any(i["severity"] == "error" for i in issues),
            "text_checked": bool(text)}


def compliance_summary(db: Session, ctx: UserContext, contractor_id: int | None) -> dict:
    """Rule-based compliance assistant: deadlines, missing documents and risk highlights."""
    cid = ctx.contractor_id if ctx.is_contractor else contractor_id
    if not cid:
        raise ValidationFailed("Select a contractor.", details=[{"field": "contractor_id", "message": "Required"}])
    ctx.ensure_contractor(cid)
    c = db.get(Contractor, cid)
    t = today()
    horizon = t + timedelta(days=60)
    deadlines, gaps, risks = [], [], []
    for lic in db.scalars(select(ContractorLicence).where(
            ContractorLicence.contractor_id == cid, ContractorLicence.is_deleted.is_(False),
            ContractorLicence.approval_status == ApprovalStatus.APPROVED)):
        if lic.expiry_date < t:
            risks.append(f"Licence {lic.licence_number} ({lic.licence_type}) at {lic.unit_name} expired on {lic.expiry_date:%d-%b-%Y}.")
        elif lic.expiry_date <= horizon:
            deadlines.append({"date": lic.expiry_date, "item": f"Licence {lic.licence_number} expires",
                              "days_left": (lic.expiry_date - t).days})
    for wo in db.scalars(select(WorkOrder).where(WorkOrder.contractor_id == cid, WorkOrder.is_deleted.is_(False),
                                                 WorkOrder.status.in_([WorkOrderStatus.ASSIGNED, WorkOrderStatus.ACKNOWLEDGED,
                                                                       WorkOrderStatus.ACTIVE]))):
        if wo.status == WorkOrderStatus.ASSIGNED:
            gaps.append(f"Work order {wo.work_order_number} is awaiting acknowledgement.")
        if wo.end_date < t:
            risks.append(f"Work order {wo.work_order_number} ended on {wo.end_date:%d-%b-%Y} but is still open.")
        elif wo.end_date <= horizon:
            deadlines.append({"date": wo.end_date, "item": f"Work order {wo.work_order_number} ends",
                              "days_left": (wo.end_date - t).days})
    for doc in db.scalars(select(ContractorDocument).where(
            ContractorDocument.contractor_id == cid, ContractorDocument.is_current.is_(True),
            ContractorDocument.is_deleted.is_(False), ContractorDocument.expiry_date.is_not(None))):
        if doc.expiry_date <= horizon:
            deadlines.append({"date": doc.expiry_date, "item": f"{doc.category.name} expires",
                              "days_left": (doc.expiry_date - t).days})
        if doc.status == DocumentStatus.REJECTED:
            gaps.append(f"'{doc.category.name}' was rejected and must be resubmitted.")
    for cat in document_service.missing_mandatory(db, DocumentEntity.CONTRACTOR, cid):
        gaps.append(f"Mandatory contractor document missing: {cat.name}.")
    emp_missing = 0
    for e in db.scalars(select(Employee).where(Employee.contractor_id == cid, Employee.is_deleted.is_(False),
                                               Employee.status == EmployeeStatus.ACTIVE)):
        if document_service.missing_mandatory(db, DocumentEntity.EMPLOYEE, e.id):
            emp_missing += 1
    if emp_missing:
        gaps.append(f"{emp_missing} active employee(s) have missing mandatory documents.")
    deadlines.sort(key=lambda d: d["date"])
    score = max(0, 100 - 20 * len(risks) - 5 * len(gaps) - 2 * len([d for d in deadlines if d["days_left"] <= 15]))
    headline = ("No compliance issues found." if not (risks or gaps) else
                f"{len(risks)} risk(s) and {len(gaps)} gap(s) need attention.")
    return {"contractor_id": cid, "contractor_name": c.name if c else None, "generated_on": t,
            "compliance_score": score, "summary": headline, "upcoming_deadlines": deadlines,
            "missing_items": gaps, "risks": risks, "provider": "rules"}

