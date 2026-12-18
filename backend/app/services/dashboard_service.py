"""Dashboard aggregates. Every figure is computed from the scoped list queries of the
respective modules, so dashboards always honour contractor isolation and CLMS unit scope."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.models import (
    AuditLog,
    Contractor,
    ContractorDocument,
    ContractorLicence,
    Employee,
    LicenceRenewal,
    Notification,
    WorkOrder,
)
from app.models.enums import ApprovalStatus as AS
from app.models.enums import ContractorStatus as CS
from app.models.enums import DocumentEntity, DocumentStatus, EmployeeStatus
from app.models.enums import WorkOrderStatus as WS
from app.services import (
    contractor_service,
    document_service,
    employee_service,
    licence_service,
    work_order_service,
)
from app.services.settings_service import get_setting
from app.utils.dates import today

LIVE_WO = (WS.ASSIGNED, WS.ACKNOWLEDGED, WS.ACTIVE)


def _count(db: Session, stmt) -> int:
    return db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0


def _group(db: Session, stmt, col) -> dict[str, int]:
    sub = stmt.order_by(None).subquery()
    rows = db.execute(select(getattr(sub.c, col.key), func.count()).group_by(getattr(sub.c, col.key)))
    return {str(k): v for k, v in rows}


def _filters(f: dict) -> dict:
    return {k: v for k, v in f.items() if v}


def _expiries(db: Session, ctx: UserContext, days: int, f: dict) -> list[dict]:
    """Upcoming (and recently passed) expiries across licences, work orders and documents."""
    t = today()
    limit = t + timedelta(days=days)
    items = []
    lic = licence_service.list_stmt(ctx, approval_status=AS.APPROVED, **_filters(
        {k: f.get(k) for k in ("contractor_id", "client_id", "legal_entity_id", "unit_id")}))
    for x in db.scalars(lic.where(ContractorLicence.expiry_date <= limit,
                                  ContractorLicence.expiry_date >= t - timedelta(days=30))):
        items.append({"type": "LICENCE", "id": x.id, "title": f"{x.licence_type} {x.licence_number}",
                      "contractor_name": x.contractor_name, "unit_name": x.unit_name, "date": x.expiry_date,
                      "days_left": (x.expiry_date - t).days, "link": f"/licences/{x.id}"})
    wos = work_order_service.list_stmt(ctx, status=",".join(LIVE_WO), **_filters(
        {k: f.get(k) for k in ("contractor_id", "client_id", "legal_entity_id", "unit_id")}))
    for x in db.scalars(wos.where(WorkOrder.end_date <= limit, WorkOrder.end_date >= t - timedelta(days=30))):
        items.append({"type": "WORK_ORDER", "id": x.id, "title": f"Work order {x.work_order_number}",
                      "contractor_name": x.contractor_name, "unit_name": x.unit_name, "date": x.end_date,
                      "days_left": (x.end_date - t).days, "link": f"/work-orders/{x.id}"})
    docs = document_service.list_stmt(ctx, status=f"{DocumentStatus.APPROVED},{DocumentStatus.SUBMITTED}",
                                      contractor_id=f.get("contractor_id"))
    for x in db.scalars(docs.where(ContractorDocument.expiry_date.is_not(None),
                                   ContractorDocument.expiry_date <= limit,
                                   ContractorDocument.expiry_date >= t - timedelta(days=30))):
        items.append({"type": "DOCUMENT", "id": x.id, "title": x.category.name, "contractor_name": x.contractor_name,
                      "unit_name": None, "date": x.expiry_date, "days_left": (x.expiry_date - t).days,
                      "link": f"/documents?id={x.id}"})
    return sorted(items, key=lambda i: i["date"])


def _recent(db: Session, stmt, n: int = 10) -> list[dict]:
    return [{"id": a.id, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id,
             "summary": a.summary, "username": a.username, "created_at": a.created_at}
            for a in db.scalars(stmt.order_by(AuditLog.id.desc()).limit(n))]


def contractor_dashboard(db: Session, ctx: UserContext) -> dict:
    cid = ctx.contractor_id
    t = today()
    warn = get_setting(db, "validity.expiring_window_days")
    contractor = db.get(Contractor, cid) if cid else None

    wo_all = work_order_service.list_stmt(ctx)
    wo_status = _group(db, wo_all, WorkOrder.status)
    expiring_wo = _count(db, wo_all.where(WorkOrder.status.in_(LIVE_WO), WorkOrder.end_date >= t,
                                          WorkOrder.end_date <= t + timedelta(days=warn)))
    emp_all = employee_service.list_stmt(ctx)
    emp_status = _group(db, emp_all, Employee.status)
    lic_all = licence_service.list_stmt(ctx)
    lic_ok = lic_all.where(ContractorLicence.approval_status == AS.APPROVED)
    expiring_lic = _count(db, lic_ok.where(ContractorLicence.expiry_date >= t,
                                           ContractorLicence.expiry_date <= t + timedelta(days=warn)))
    expired_lic = _count(db, lic_ok.where(ContractorLicence.expiry_date < t))
    docs = document_service.list_stmt(ctx)
    doc_status = _group(db, docs, ContractorDocument.status)
    pending_lic = _count(db, lic_all.where(ContractorLicence.approval_status == AS.SUBMITTED))
    pending_ren = _count(db, licence_service.renewals_stmt(ctx, status=AS.SUBMITTED))
    pending_reg = 1 if contractor and contractor.status in (CS.SUBMITTED, CS.UNDER_REVIEW) else 0

    # employee strength per live work order
    strength = []
    for wo in db.scalars(wo_all.where(WorkOrder.status.in_(LIVE_WO)).order_by(WorkOrder.end_date)):
        strength.append({"work_order_number": wo.work_order_number, "unit_name": wo.unit_name,
                         "approved": wo.approved_manpower, "deployed": work_order_service.deployed_count(db, wo.id)})

    tasks = []
    if contractor and contractor.status in (CS.DRAFT, CS.REJECTED):
        tasks.append({"type": "REGISTRATION", "title": "Complete and submit your contractor registration"
                      if contractor.status == CS.DRAFT else "Registration rejected — correct and resubmit",
                      "link": "/registration", "severity": "error" if contractor.status == CS.REJECTED else "warning"})
    n = wo_status.get(WS.ASSIGNED, 0)
    if n:
        tasks.append({"type": "WORK_ORDER", "title": f"{n} work order(s) awaiting your acknowledgement",
                      "link": "/work-orders?status=ASSIGNED", "severity": "warning"})
    n = doc_status.get(DocumentStatus.REJECTED, 0)
    if n:
        tasks.append({"type": "DOCUMENT", "title": f"{n} rejected document(s) to resubmit",
                      "link": "/documents?status=REJECTED", "severity": "error"})
    n = _count(db, lic_all.where(ContractorLicence.approval_status.in_([AS.DRAFT, AS.REJECTED])))
    if n:
        tasks.append({"type": "LICENCE", "title": f"{n} licence(s) in draft or rejected — submit for approval",
                      "link": "/licences", "severity": "warning"})
    no_renewal = 0
    for lic in db.scalars(lic_ok.where(ContractorLicence.expiry_date <= t + timedelta(days=warn))):
        if not db.scalar(select(LicenceRenewal.id).where(LicenceRenewal.licence_id == lic.id,
                                                         LicenceRenewal.status.in_([AS.DRAFT, AS.SUBMITTED]))):
            no_renewal += 1
    if no_renewal:
        tasks.append({"type": "LICENCE", "title": f"{no_renewal} licence(s) expiring or expired without a renewal application",
                      "link": "/licences?validity=EXPIRING", "severity": "error"})
    missing_docs = sum(1 for e in db.scalars(emp_all.where(Employee.status == EmployeeStatus.ACTIVE))
                       if document_service.missing_mandatory(db, DocumentEntity.EMPLOYEE, e.id))
    if missing_docs:
        tasks.append({"type": "EMPLOYEE", "title": f"{missing_docs} active employee(s) with missing mandatory documents",
                      "link": "/employees", "severity": "warning"})

    notes = list(db.scalars(select(Notification).where(Notification.user_id == ctx.id)
                            .order_by(Notification.id.desc()).limit(6)))
    return {
        "contractor": {"id": cid, "name": contractor.name if contractor else None,
                       "status": contractor.status if contractor else None,
                       "reference_no": contractor.reference_no if contractor else None},
        "cards": {
            "total_work_orders": sum(wo_status.values()),
            "active_work_orders": wo_status.get(WS.ACTIVE, 0),
            "expiring_work_orders": expiring_wo,
            "total_employees": sum(emp_status.values()),
            "active_employees": emp_status.get(EmployeeStatus.ACTIVE, 0),
            "pending_approvals": pending_lic + pending_ren + pending_reg,
            "pending_documents": doc_status.get(DocumentStatus.SUBMITTED, 0),
            "approved_documents": doc_status.get(DocumentStatus.APPROVED, 0),
            "rejected_documents": doc_status.get(DocumentStatus.REJECTED, 0),
            "expiring_licences": expiring_lic,
            "expired_licences": expired_lic,
        },
        "work_order_status": [{"status": k, "count": v} for k, v in sorted(wo_status.items())],
        "employee_strength": strength,
        "employee_status": [{"status": k, "count": v} for k, v in sorted(emp_status.items())],
        "document_status": [{"status": k, "count": v} for k, v in sorted(doc_status.items())],
        "expiry_calendar": _expiries(db, ctx, 120, {}),
        "upcoming_expiries": [i for i in _expiries(db, ctx, warn, {})],
        "recent_activities": _recent(db, select(AuditLog).where(AuditLog.contractor_id == (cid or -1))),
        "pending_tasks": tasks,
        "notifications": [{"id": x.id, "title": x.title, "message": x.message, "severity": x.severity,
                           "is_read": x.is_read, "link": x.link, "created_at": x.created_at} for x in notes],
    }


def admin_dashboard(db: Session, ctx: UserContext, f: dict) -> dict:
    t = today()
    warn = get_setting(db, "validity.expiring_window_days")
    org = _filters({k: f.get(k) for k in ("client_id", "legal_entity_id", "unit_id")})
    cfil = _filters({**org, "date_from": f.get("date_from"), "date_to": f.get("date_to")})

    contractors = contractor_service.list_stmt(ctx, **cfil)
    if f.get("contractor_id"):
        contractors = contractors.where(Contractor.id == f["contractor_id"])
    c_status = _group(db, contractors, Contractor.status)
    scoped = {**org, **_filters({"contractor_id": f.get("contractor_id")})}
    lic = licence_service.list_stmt(ctx, **scoped)
    lic_status = _group(db, lic, ContractorLicence.approval_status)
    lic_ok = lic.where(ContractorLicence.approval_status == AS.APPROVED)
    validity = {
        "VALID": _count(db, lic_ok.where(ContractorLicence.expiry_date > t + timedelta(days=warn))),
        "EXPIRING": _count(db, lic_ok.where(ContractorLicence.expiry_date >= t,
                                            ContractorLicence.expiry_date <= t + timedelta(days=warn))),
        "EXPIRED": _count(db, lic_ok.where(ContractorLicence.expiry_date < t)),
    }
    renewals = licence_service.renewals_stmt(ctx, status=AS.SUBMITTED)
    if f.get("contractor_id"):
        renewals = renewals.where(LicenceRenewal.contractor_id == f["contractor_id"])
    wos = work_order_service.list_stmt(ctx, **scoped)
    wo_status = _group(db, wos, WorkOrder.status)
    emps = employee_service.list_stmt(ctx, **scoped)
    emp_active = emps.where(Employee.status == EmployeeStatus.ACTIVE)
    docs = document_service.list_stmt(ctx, contractor_id=f.get("contractor_id"), unit_id=f.get("unit_id"))
    doc_status = _group(db, docs, ContractorDocument.status)

    by_unit: Counter = Counter()
    by_contractor: Counter = Counter()
    for e in db.scalars(emp_active):
        by_unit[e.unit_name or "Not deployed"] += 1
        by_contractor[e.contractor_name or "-"] += 1

    trend: Counter = Counter()
    since = (t.replace(day=1) - timedelta(days=150)).replace(day=1)
    for c in db.scalars(contractors.where(Contractor.submitted_at.is_not(None))):
        if c.submitted_at.date() >= since:
            trend[c.submitted_at.strftime("%Y-%m")] += 1
    months = []
    m = since
    while m <= t:
        months.append(m.strftime("%Y-%m"))
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)

    queue = []
    for c in db.scalars(contractors.where(Contractor.status.in_([CS.SUBMITTED, CS.UNDER_REVIEW]))
                        .order_by(Contractor.submitted_at).limit(10)):
        queue.append({"type": "CONTRACTOR", "id": c.id, "title": f"Registration {c.reference_no} — {c.name}",
                      "submitted_at": c.submitted_at, "link": f"/admin/contractors/{c.id}"})
    for x in db.scalars(lic.where(ContractorLicence.approval_status == AS.SUBMITTED)
                        .order_by(ContractorLicence.submitted_at).limit(10)):
        queue.append({"type": "LICENCE", "id": x.id, "title": f"Licence {x.licence_number} — {x.contractor_name}",
                      "submitted_at": x.submitted_at, "link": f"/licences/{x.id}"})
    for r in db.scalars(renewals.order_by(LicenceRenewal.submitted_at).limit(10)):
        queue.append({"type": "RENEWAL", "id": r.licence_id, "title": f"Renewal of {r.previous_licence_number} — {r.contractor_name}",
                      "submitted_at": r.submitted_at, "link": f"/licences/{r.licence_id}"})
    for d in db.scalars(docs.where(ContractorDocument.status == DocumentStatus.SUBMITTED)
                        .order_by(ContractorDocument.created_at).limit(10)):
        queue.append({"type": "DOCUMENT", "id": d.id, "title": f"{d.category.name} — {d.contractor_name}",
                      "submitted_at": d.created_at, "link": f"/documents?id={d.id}"})
    queue.sort(key=lambda q: q["submitted_at"] or t)

    audit = select(AuditLog)
    if ctx.allowed_unit_ids is not None or f.get("contractor_id"):
        ids = select(contractors.order_by(None).subquery().c.id)
        audit = audit.where(AuditLog.contractor_id.in_(ids))
    return {
        "cards": {
            "total_contractors": sum(c_status.values()),
            "active_contractors": c_status.get(CS.ACTIVE, 0),
            "pending_registrations": c_status.get(CS.SUBMITTED, 0) + c_status.get(CS.UNDER_REVIEW, 0),
            "pending_licences": lic_status.get(AS.SUBMITTED, 0),
            "pending_renewals": _count(db, renewals),
            "pending_documents": doc_status.get(DocumentStatus.SUBMITTED, 0),
            "total_work_orders": sum(wo_status.values()),
            "active_work_orders": wo_status.get(WS.ACTIVE, 0),
            "expiring_work_orders": _count(db, wos.where(WorkOrder.status.in_(LIVE_WO), WorkOrder.end_date >= t,
                                                         WorkOrder.end_date <= t + timedelta(days=warn))),
            "active_employees": _count(db, emp_active),
            "expiring_licences": validity["EXPIRING"],
            "expired_licences": validity["EXPIRED"],
        },
        "contractor_status": [{"status": k, "count": v} for k, v in sorted(c_status.items())],
        "licence_validity": [{"status": k, "count": v} for k, v in validity.items()],
        "work_order_status": [{"status": k, "count": v} for k, v in sorted(wo_status.items())],
        "document_status": [{"status": k, "count": v} for k, v in sorted(doc_status.items())],
        "employees_by_unit": [{"name": k, "count": v} for k, v in by_unit.most_common(10)],
        "employees_by_contractor": [{"name": k, "count": v} for k, v in by_contractor.most_common(10)],
        "registration_trend": [{"month": mth, "count": trend.get(mth, 0)} for mth in months],
        "approval_queue": queue[:15],
        "upcoming_expiries": _expiries(db, ctx, warn, f)[:20],
        "recent_activities": _recent(db, audit),
    }
