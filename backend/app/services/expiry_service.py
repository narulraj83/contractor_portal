"""Daily expiry checks for licences, work orders and documents.

Each record gets at most one alert per configured threshold ("bucket"): with thresholds
[90, 60, 30, 15, 7, 0] a licence with 58 days left falls in bucket 60. The bucket is part of
the notification dedup key (user + record + expiry date + bucket), so re-running the job,
running it on several workers, or missing a day never produces duplicates or gaps."""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Contractor, ContractorDocument, ContractorLicence, WorkOrder
from app.models.enums import ApprovalStatus, ContractorStatus, DocumentStatus, WorkOrderStatus
from app.services import notification_service as ns
from app.services.notification_service import Event
from app.services.settings_service import get_setting
from app.utils.dates import today

log = logging.getLogger(__name__)


def bucket_for(days_left: int, thresholds: list[int]) -> int | None:
    """Smallest threshold >= days_left, or None if the record is not yet within any window."""
    eligible = [t for t in thresholds if days_left <= t]
    return min(eligible) if eligible else None


def _live_contractor(db: Session, contractor_id: int | None) -> bool:
    c = db.get(Contractor, contractor_id) if contractor_id else None
    return bool(c and c.status in (ContractorStatus.APPROVED, ContractorStatus.ACTIVE))


def check_licences(db: Session) -> int:
    thresholds = get_setting(db, "alerts.licence_expiry_days")
    horizon = today() + timedelta(days=max(thresholds))
    created = 0
    rows = db.scalars(select(ContractorLicence).where(
        ContractorLicence.approval_status == ApprovalStatus.APPROVED, ContractorLicence.is_deleted.is_(False),
        ContractorLicence.expiry_date <= horizon))
    for lic in rows:
        if not _live_contractor(db, lic.contractor_id):
            continue
        left = (lic.expiry_date - today()).days
        recipients = ns.contractor_users(db, lic.contractor_id) + ns.clms_users_with(db, "licence:approve", [lic.unit_id])
        if left < 0:
            created += ns.notify(
                db, recipients, Event.LICENCE_EXPIRED, f"Licence expired: {lic.licence_number}",
                f"Licence {lic.licence_number} ({lic.licence_type}) of {lic.contractor_name} at {lic.unit_name} "
                f"expired on {lic.expiry_date:%d-%b-%Y}. New deployments at this unit are blocked until it is renewed.",
                severity="error", entity_type="licence", entity_id=lic.id, link=f"/licences/{lic.id}",
                contractor_id=lic.contractor_id, dedup_key=f"licence:{lic.id}:{lic.expiry_date}:expired")
            continue
        b = bucket_for(left, thresholds)
        if b is None:
            continue
        when = "today" if left == 0 else f"in {left} day(s)"
        created += ns.notify(
            db, recipients, Event.LICENCE_EXPIRING, f"Licence expiring {when}: {lic.licence_number}",
            f"Licence {lic.licence_number} ({lic.licence_type}) of {lic.contractor_name} at {lic.unit_name} expires "
            f"on {lic.expiry_date:%d-%b-%Y}. Please apply for renewal.",
            severity="warning" if left > 7 else "error", entity_type="licence", entity_id=lic.id,
            link=f"/licences/{lic.id}", contractor_id=lic.contractor_id,
            dedup_key=f"licence:{lic.id}:{lic.expiry_date}:{b}")
    return created


def check_work_orders(db: Session) -> int:
    thresholds = get_setting(db, "alerts.work_order_expiry_days")
    horizon = today() + timedelta(days=max(thresholds))
    created = 0
    rows = db.scalars(select(WorkOrder).where(
        WorkOrder.is_deleted.is_(False), WorkOrder.contractor_id.is_not(None),
        WorkOrder.status.in_([WorkOrderStatus.ASSIGNED, WorkOrderStatus.ACKNOWLEDGED, WorkOrderStatus.ACTIVE]),
        WorkOrder.end_date <= horizon))
    for wo in rows:
        left = (wo.end_date - today()).days
        b = "expired" if left < 0 else bucket_for(left, thresholds)
        if b is None:
            continue
        recipients = ns.contractor_users(db, wo.contractor_id) + ns.clms_users_with(db, "work_order:edit", [wo.unit_id])
        msg = (f"Work order {wo.work_order_number} at {wo.unit_name} "
               + (f"ended on {wo.end_date:%d-%b-%Y}. New deployments are blocked." if left < 0
                  else f"ends on {wo.end_date:%d-%b-%Y} ({left} day(s) left)."))
        created += ns.notify(
            db, recipients, Event.WORK_ORDER_EXPIRING,
            f"Work order {'expired' if left < 0 else 'expiring'}: {wo.work_order_number}", msg,
            severity="error" if left <= 7 else "warning", entity_type="work_order", entity_id=wo.id,
            link=f"/work-orders/{wo.id}", contractor_id=wo.contractor_id,
            dedup_key=f"work_order:{wo.id}:{wo.end_date}:{b}")
    return created


def check_documents(db: Session) -> int:
    thresholds = get_setting(db, "alerts.document_expiry_days")
    horizon = today() + timedelta(days=max(thresholds))
    created = 0
    rows = db.scalars(select(ContractorDocument).where(
        ContractorDocument.is_deleted.is_(False), ContractorDocument.is_current.is_(True),
        ContractorDocument.status.in_([DocumentStatus.APPROVED, DocumentStatus.SUBMITTED]),
        ContractorDocument.expiry_date.is_not(None), ContractorDocument.expiry_date <= horizon))
    for doc in rows:
        if not _live_contractor(db, doc.contractor_id):
            continue
        left = (doc.expiry_date - today()).days
        b = "expired" if left < 0 else bucket_for(left, thresholds)
        if b is None:
            continue
        created += ns.notify(
            db, ns.contractor_users(db, doc.contractor_id), Event.DOCUMENT_EXPIRING,
            f"Document {'expired' if left < 0 else 'expiring'}: {doc.category.name}",
            f"'{doc.category.name}' ({doc.document_number or doc.original_filename}) "
            + (f"expired on {doc.expiry_date:%d-%b-%Y}." if left < 0 else f"expires on {doc.expiry_date:%d-%b-%Y}.")
            + " Please upload a renewed document.",
            severity="error" if left <= 7 else "warning", entity_type="document", entity_id=doc.id,
            link=f"/documents?id={doc.id}", contractor_id=doc.contractor_id,
            dedup_key=f"document:{doc.id}:{doc.expiry_date}:{b}")
    return created


def activate_due_work_orders(db: Session) -> int:
    rows = list(db.scalars(select(WorkOrder).where(
        WorkOrder.status == WorkOrderStatus.ACKNOWLEDGED, WorkOrder.start_date <= today(),
        WorkOrder.end_date >= today(), WorkOrder.is_deleted.is_(False))))
    for wo in rows:
        wo.status = WorkOrderStatus.ACTIVE
    return len(rows)


def run_all(db: Session) -> dict:
    result = {
        "work_orders_activated": activate_due_work_orders(db),
        "licence_alerts": check_licences(db),
        "work_order_alerts": check_work_orders(db),
        "document_alerts": check_documents(db),
    }
    db.commit()
    log.info("Expiry check completed: %s", result)
    return result
