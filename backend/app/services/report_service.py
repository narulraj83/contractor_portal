"""Report catalogue. Each report builds scoped rows (via the modules' scoped list queries),
then generic search / sort / pagination / export is applied."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.core.exceptions import NotFound
from app.core.security import mask_value
from app.models import (
    AuditLog,
    Contractor,
    ContractorDocument,
    ContractorLicence,
    Employee,
    EmployeeWorkOrderMapping,
    LicenceRenewal,
    LookupValue,
    User,
    WorkOrder,
)
from app.models.enums import ApprovalStatus as AS
from app.models.enums import ContractorStatus as CS
from app.models.enums import DocumentStatus, EmployeeStatus
from app.models.enums import WorkOrderStatus as WS
from app.services import (
    contractor_service,
    document_service,
    employee_service,
    licence_service,
    work_order_service,
)
from app.services.settings_service import get_setting
from app.utils.dates import today, validity

MAX_ROWS = 20000


@dataclass
class Report:
    key: str
    title: str
    description: str
    columns: list[dict]
    builder: Callable[[Session, UserContext, dict], list[dict]]
    filters: tuple[str, ...] = ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status")
    default_sort: str | None = None


def col(key: str, label: str, width: float = 1, kind: str = "text") -> dict:
    return {"key": key, "label": label, "width": width, "type": kind}


def _org(f: dict) -> dict:
    return {k: f[k] for k in ("client_id", "legal_entity_id", "unit_id", "contractor_id") if f.get(k)}


def _days(d: date | None) -> int | None:
    return (d - today()).days if d else None


# ---------- builders ----------
def contractor_master(db, ctx, f):
    stmt = contractor_service.list_stmt(ctx, status=f.get("status"), **{k: v for k, v in _org(f).items() if k != "contractor_id"},
                                        date_from=f.get("date_from"), date_to=f.get("date_to"))
    if f.get("contractor_id"):
        stmt = stmt.where(Contractor.id == f["contractor_id"])
    out = []
    for c in db.scalars(stmt.limit(MAX_ROWS)):
        item = contractor_service.list_item(c)
        out.append({**item, "district": c.district, "registration_number": c.registration_number,
                    "units": ", ".join(item["units"]), "bank_name": c.bank_name, "ifsc_code": c.ifsc_code})
    return out


def registration_status(db, ctx, f):
    rows = contractor_master(db, ctx, f)
    for r in rows:
        c = db.get(Contractor, r["id"])
        r["last_remarks"] = c.last_remarks
        r["days_pending"] = (datetime.now().date() - c.submitted_at.date()).days if c.submitted_at and \
            c.status in (CS.SUBMITTED, CS.UNDER_REVIEW) else None
    return rows


def _licence_row(db, x: ContractorLicence, warn: int) -> dict:
    lv = licence_service.licence_types(db).get(x.licence_type)
    return {"id": x.id, "contractor_name": x.contractor_name, "contractor_reference_no": x.contractor_reference_no,
            "licence_number": x.licence_number, "licence_type": lv.label if lv else x.licence_type,
            "issuing_authority": x.issuing_authority, "client_name": x.client_name, "unit_name": x.unit_name,
            "issue_date": x.issue_date, "expiry_date": x.expiry_date, "approved_manpower": x.approved_manpower,
            "deployed": licence_service.deployed_count(db, x.contractor_id, x.unit_id),
            "approval_status": x.approval_status, "renewal_count": x.renewal_count,
            "validity": validity(x.expiry_date, warn, None if x.renewal_count else x.issue_date)
            if x.approval_status == AS.APPROVED else "-",
            "days_to_expiry": _days(x.expiry_date)}


def licence_register(db, ctx, f):
    warn = get_setting(db, "validity.expiring_window_days")
    stmt = licence_service.list_stmt(ctx, approval_status=f.get("status"), **_org(f))
    if f.get("date_from"):
        stmt = stmt.where(ContractorLicence.expiry_date >= f["date_from"])
    if f.get("date_to"):
        stmt = stmt.where(ContractorLicence.expiry_date <= f["date_to"])
    return [_licence_row(db, x, warn) for x in db.scalars(stmt.limit(MAX_ROWS))]


def licence_expiry(db, ctx, f):
    days = int(f.get("days") or 90)
    warn = get_setting(db, "validity.expiring_window_days")
    stmt = licence_service.list_stmt(ctx, approval_status=AS.APPROVED, **_org(f)).where(
        ContractorLicence.expiry_date <= today() + timedelta(days=days))
    rows = [_licence_row(db, x, warn) for x in db.scalars(stmt.limit(MAX_ROWS))]
    if f.get("status"):
        rows = [r for r in rows if r["validity"] in f["status"].split(",")]
    return rows


def licence_renewal_status(db, ctx, f):
    stmt = licence_service.renewals_stmt(ctx, status=f.get("status"))
    org = _org(f)
    if org.get("contractor_id"):
        stmt = stmt.where(LicenceRenewal.contractor_id == org["contractor_id"])
    if org.get("unit_id"):
        stmt = stmt.where(ContractorLicence.unit_id == org["unit_id"])
    if org.get("client_id"):
        stmt = stmt.where(ContractorLicence.client_id == org["client_id"])
    out = []
    for r in db.scalars(stmt.limit(MAX_ROWS)):
        out.append({"id": r.id, "contractor_name": r.contractor_name, "licence_number": r.licence.licence_number,
                    "licence_type": r.licence.licence_type, "unit_name": r.licence.unit_name, "status": r.status,
                    "previous_expiry_date": r.previous_expiry_date, "new_licence_number": r.new_licence_number,
                    "new_expiry_date": r.new_expiry_date, "new_approved_manpower": r.new_approved_manpower,
                    "submitted_at": r.submitted_at, "reviewed_at": r.reviewed_at, "review_remarks": r.review_remarks})
    return out


def _wo_row(db, w: WorkOrder) -> dict:
    n = work_order_service.deployed_count(db, w.id)
    return {"id": w.id, "work_order_number": w.work_order_number, "contractor_name": w.contractor_name,
            "client_name": w.client_name, "unit_name": w.unit_name, "department": w.department,
            "work_order_type": w.work_order_type, "work_description": w.work_description,
            "start_date": w.start_date, "end_date": w.end_date, "contract_value": w.contract_value,
            "approved_manpower": w.approved_manpower, "deployed": n, "vacancies": max(0, w.approved_manpower - n),
            "status": w.status, "extensions": len(w.extensions), "days_to_expiry": _days(w.end_date)}


def work_order_register(db, ctx, f):
    stmt = work_order_service.list_stmt(ctx, status=f.get("status"), date_from=f.get("date_from"),
                                        date_to=f.get("date_to"), **_org(f))
    return [_wo_row(db, w) for w in db.scalars(stmt.limit(MAX_ROWS))]


def work_order_expiry(db, ctx, f):
    days = int(f.get("days") or 60)
    stmt = work_order_service.list_stmt(ctx, status=f.get("status") or ",".join([WS.ASSIGNED, WS.ACKNOWLEDGED, WS.ACTIVE]),
                                        **_org(f)).where(WorkOrder.end_date <= today() + timedelta(days=days))
    return [_wo_row(db, w) for w in db.scalars(stmt.limit(MAX_ROWS))]


def employee_register(db, ctx, f):
    stmt = employee_service.list_stmt(ctx, status=f.get("status"), **_org(f))
    if f.get("date_from"):
        stmt = stmt.where(Employee.date_of_joining >= f["date_from"])
    if f.get("date_to"):
        stmt = stmt.where(Employee.date_of_joining <= f["date_to"])
    sensitive = ctx.has("employee:view_sensitive")
    out = []
    for e in db.scalars(stmt.limit(MAX_ROWS)):
        out.append({"id": e.id, "employee_code": e.employee_code, "name": e.name, "gender": e.gender,
                    "date_of_birth": e.date_of_birth, "mobile": e.mobile, "contractor_name": e.contractor_name,
                    "unit_name": e.unit_name, "department": e.department, "designation": e.designation,
                    "category": e.category, "date_of_joining": e.date_of_joining,
                    "work_order_number": e.work_order_number, "status": e.status, "exit_date": e.exit_date,
                    "uan": e.uan if sensitive else mask_value(e.uan),
                    "esi_number": e.esi_number if sensitive else mask_value(e.esi_number)})
    return out


def employee_deployment(db, ctx, f):
    stmt = select(EmployeeWorkOrderMapping).join(Employee, Employee.id == EmployeeWorkOrderMapping.employee_id)\
        .where(Employee.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, EmployeeWorkOrderMapping.contractor_id, EmployeeWorkOrderMapping.unit_id)
    org = _org(f)
    if org.get("contractor_id"):
        stmt = stmt.where(EmployeeWorkOrderMapping.contractor_id == org["contractor_id"])
    if org.get("unit_id"):
        stmt = stmt.where(EmployeeWorkOrderMapping.unit_id == org["unit_id"])
    if f.get("status") == "CURRENT":
        stmt = stmt.where(EmployeeWorkOrderMapping.is_current.is_(True))
    elif f.get("status") == "ENDED":
        stmt = stmt.where(EmployeeWorkOrderMapping.is_current.is_(False))
    if f.get("date_from"):
        stmt = stmt.where(EmployeeWorkOrderMapping.from_date >= f["date_from"])
    if f.get("date_to"):
        stmt = stmt.where(EmployeeWorkOrderMapping.from_date <= f["date_to"])
    out = []
    for m in db.scalars(stmt.limit(MAX_ROWS)):
        e = m.employee
        out.append({"id": m.id, "employee_code": e.employee_code, "name": e.name, "contractor_name": e.contractor_name,
                    "work_order_number": m.work_order_number, "unit_name": m.work_order.unit_name if m.work_order else None,
                    "from_date": m.from_date, "to_date": m.to_date, "status": "CURRENT" if m.is_current else "ENDED",
                    "end_reason": m.end_reason, "designation": e.designation})
    return out


def employee_strength(db, ctx, f):
    stmt = employee_service.list_stmt(ctx, status=EmployeeStatus.ACTIVE, **_org(f))
    groups: dict[tuple, dict] = defaultdict(lambda: {"active": 0, "deployed": 0})
    for e in db.scalars(stmt.limit(MAX_ROWS * 5)):
        g = groups[(e.contractor_id, e.contractor_name, e.unit_id, e.unit_name)]
        g["active"] += 1
        g["deployed"] += 1 if e.current_work_order_id else 0
    wo_stmt = work_order_service.list_stmt(ctx, status=WS.ACTIVE, **_org(f))
    wo_mp: dict[tuple, int] = defaultdict(int)
    for w in db.scalars(wo_stmt):
        wo_mp[(w.contractor_id, w.unit_id)] += w.approved_manpower
        groups.setdefault((w.contractor_id, w.contractor_name, w.unit_id, w.unit_name), {"active": 0, "deployed": 0})
    out = []
    for (cid, cname, uid, uname), g in groups.items():
        lic = licence_service.valid_licences(db, cid, uid) if uid else []
        out.append({"contractor_name": cname, "unit_name": uname or "Not deployed", "active_employees": g["active"],
                    "deployed": g["deployed"], "work_order_manpower": wo_mp.get((cid, uid), 0),
                    "licensed_manpower": max((x.approved_manpower for x in lic), default=0)})
    return out


def pending_approvals(db, ctx, f):
    t = today()
    out = []
    org = _org(f)
    cstmt = contractor_service.list_stmt(ctx, status=f"{CS.SUBMITTED},{CS.UNDER_REVIEW}",
                                         **{k: v for k, v in org.items() if k != "contractor_id"})
    for c in db.scalars(cstmt):
        if org.get("contractor_id") and c.id != org["contractor_id"]:
            continue
        out.append({"type": "Contractor registration", "reference": c.reference_no, "contractor_name": c.name,
                    "item": c.name, "status": c.status, "submitted_at": c.submitted_at,
                    "age_days": (t - c.submitted_at.date()).days if c.submitted_at else None})
    for x in db.scalars(licence_service.list_stmt(ctx, approval_status=AS.SUBMITTED, **org)):
        out.append({"type": "Licence", "reference": x.licence_number, "contractor_name": x.contractor_name,
                    "item": f"{x.licence_type} at {x.unit_name}", "status": x.approval_status,
                    "submitted_at": x.submitted_at, "age_days": (t - x.submitted_at.date()).days if x.submitted_at else None})
    for r in db.scalars(licence_service.renewals_stmt(ctx, status=AS.SUBMITTED)):
        if org.get("contractor_id") and r.contractor_id != org["contractor_id"]:
            continue
        out.append({"type": "Licence renewal", "reference": r.previous_licence_number, "contractor_name": r.contractor_name,
                    "item": f"Renew until {r.new_expiry_date:%d-%m-%Y}", "status": r.status,
                    "submitted_at": r.submitted_at, "age_days": (t - r.submitted_at.date()).days if r.submitted_at else None})
    for d in db.scalars(document_service.list_stmt(ctx, status=DocumentStatus.SUBMITTED,
                                                   contractor_id=org.get("contractor_id"), unit_id=org.get("unit_id"))):
        out.append({"type": "Document", "reference": d.document_number or d.original_filename,
                    "contractor_name": d.contractor_name, "item": f"{d.category.name} v{d.version}", "status": d.status,
                    "submitted_at": d.created_at, "age_days": (t - d.created_at.date()).days})
    if f.get("status"):
        out = [o for o in out if o["type"] in f["status"].split(",")]
    return out


def _doc_row(d: ContractorDocument) -> dict:
    return {"id": d.id, "contractor_name": d.contractor_name, "group_name": d.group_name,
            "category_name": d.category_name, "entity_type": d.entity_type, "document_number": d.document_number,
            "original_filename": d.original_filename, "version": d.version, "status": d.status,
            "issue_date": d.issue_date, "expiry_date": d.expiry_date, "days_to_expiry": _days(d.expiry_date),
            "uploaded_at": d.created_at, "reviewed_at": d.reviewed_at, "review_remarks": d.review_remarks}


def document_status(db, ctx, f):
    org = _org(f)
    stmt = document_service.list_stmt(ctx, status=f.get("status"), contractor_id=org.get("contractor_id"),
                                      unit_id=org.get("unit_id"))
    if f.get("date_from"):
        stmt = stmt.where(func.date(ContractorDocument.created_at) >= f["date_from"])
    if f.get("date_to"):
        stmt = stmt.where(func.date(ContractorDocument.created_at) <= f["date_to"])
    return [_doc_row(d) for d in db.scalars(stmt.limit(MAX_ROWS))]


def document_expiry(db, ctx, f):
    days = int(f.get("days") or 60)
    org = _org(f)
    stmt = document_service.list_stmt(ctx, status=f.get("status") or f"{DocumentStatus.APPROVED},{DocumentStatus.SUBMITTED}",
                                      contractor_id=org.get("contractor_id"), unit_id=org.get("unit_id"),
                                      expiring_within=days)
    return [_doc_row(d) for d in db.scalars(stmt.limit(MAX_ROWS))]


def contractor_activity(db, ctx, f):
    stmt = select(AuditLog)
    if ctx.is_contractor:
        stmt = stmt.where(AuditLog.contractor_id == ctx.contractor_id)
    else:
        visible = contractor_service.list_stmt(ctx, status=",".join(s.value for s in CS))
        stmt = stmt.where(AuditLog.contractor_id.in_(select(visible.order_by(None).subquery().c.id)))
        if f.get("contractor_id"):
            stmt = stmt.where(AuditLog.contractor_id == f["contractor_id"])
    if f.get("date_from"):
        stmt = stmt.where(func.date(AuditLog.created_at) >= f["date_from"])
    if f.get("date_to"):
        stmt = stmt.where(func.date(AuditLog.created_at) <= f["date_to"])
    if f.get("status"):
        stmt = stmt.where(AuditLog.action.in_(f["status"].split(",")))
    names = {c.id: c.name for c in db.scalars(select(Contractor))}
    rows = list(db.scalars(stmt.order_by(AuditLog.id.desc()).limit(MAX_ROWS)))
    users = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({r.user_id for r in rows if r.user_id})))}
    return [{"id": a.id, "created_at": a.created_at, "contractor_name": names.get(a.contractor_id),
             "user": users.get(a.user_id, a.username), "action": a.action, "entity_type": a.entity_type,
             "entity_id": a.entity_id, "summary": a.summary} for a in rows]


C_MASTER = [col("reference_no", "Reference No"), col("name", "Contractor", 2), col("company_type", "Company Type"),
            col("pan", "PAN"), col("gstin", "GSTIN", 1.2), col("state", "State"), col("district", "District"),
            col("contact_person", "Contact"), col("contact_mobile", "Mobile"), col("contact_email", "Email", 1.5),
            col("units", "Units", 1.5), col("status", "Status"), col("approved_at", "Approved On", 1, "datetime")]
LIC = [col("contractor_name", "Contractor", 1.6), col("licence_number", "Licence No", 1.3),
       col("licence_type", "Type", 1.5), col("issuing_authority", "Authority", 1.3), col("unit_name", "Unit"),
       col("issue_date", "Issue Date", 1, "date"), col("expiry_date", "Expiry Date", 1, "date"),
       col("approved_manpower", "Manpower", 0.8, "number"), col("deployed", "Deployed", 0.8, "number"),
       col("approval_status", "Approval"), col("validity", "Validity"),
       col("days_to_expiry", "Days Left", 0.7, "number"), col("renewal_count", "Renewals", 0.7, "number")]
WO = [col("work_order_number", "Work Order", 1.2), col("contractor_name", "Contractor", 1.6), col("unit_name", "Unit"),
      col("department", "Department"), col("work_order_type", "Type"), col("start_date", "Start", 1, "date"),
      col("end_date", "End", 1, "date"), col("contract_value", "Value", 1, "number"),
      col("approved_manpower", "Manpower", 0.8, "number"), col("deployed", "Deployed", 0.8, "number"),
      col("vacancies", "Vacant", 0.7, "number"), col("status", "Status"), col("extensions", "Ext.", 0.5, "number"),
      col("days_to_expiry", "Days Left", 0.7, "number")]
DOC = [col("contractor_name", "Contractor", 1.5), col("group_name", "Group", 1.2), col("category_name", "Document", 1.6),
       col("document_number", "Number"), col("original_filename", "File", 1.5), col("version", "Ver", 0.5, "number"),
       col("status", "Status"), col("issue_date", "Issued", 1, "date"), col("expiry_date", "Expiry", 1, "date"),
       col("days_to_expiry", "Days Left", 0.7, "number"), col("uploaded_at", "Uploaded", 1, "datetime"),
       col("review_remarks", "Remarks", 1.5)]

REPORTS: dict[str, Report] = {r.key: r for r in [
    Report("contractor-master", "Contractor Master Report", "All contractors with company, contact and unit details",
           C_MASTER, contractor_master, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("contractor-registration-status", "Contractor Registration Status Report",
           "Registration workflow status, review remarks and ageing",
           [col("reference_no", "Reference No"), col("name", "Contractor", 2), col("status", "Status"),
            col("submitted_at", "Submitted", 1, "datetime"), col("approved_at", "Approved", 1, "datetime"),
            col("days_pending", "Days Pending", 0.8, "number"), col("last_remarks", "Last Remarks", 2)],
           registration_status, ("client_id", "legal_entity_id", "unit_id", "status", "date_from", "date_to")),
    Report("licence-register", "Contractor Licence Register", "All licences with validity and manpower",
           LIC, licence_register, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("licence-expiry", "Licence Expiry Report", "Approved licences expiring within N days or already expired",
           LIC, licence_expiry, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "days"), "expiry_date"),
    Report("licence-renewal-status", "Licence Renewal Status Report", "Renewal applications and their review status",
           [col("contractor_name", "Contractor", 1.6), col("licence_number", "Licence No", 1.3), col("licence_type", "Type"),
            col("unit_name", "Unit"), col("status", "Status"), col("previous_expiry_date", "Old Expiry", 1, "date"),
            col("new_licence_number", "New Licence No", 1.3), col("new_expiry_date", "New Expiry", 1, "date"),
            col("new_approved_manpower", "New Manpower", 0.8, "number"), col("submitted_at", "Submitted", 1, "datetime"),
            col("reviewed_at", "Reviewed", 1, "datetime"), col("review_remarks", "Remarks", 1.5)],
           licence_renewal_status, ("client_id", "unit_id", "contractor_id", "status")),
    Report("work-order-register", "Work Order Register", "All work orders with manpower utilisation",
           WO, work_order_register, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("work-order-expiry", "Work Order Expiry Report", "Live work orders ending within N days or already ended",
           WO, work_order_expiry, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "days"), "end_date"),
    Report("employee-register", "Contractor Employee Register", "Employees with employment and statutory details",
           [col("employee_code", "Emp Code"), col("name", "Name", 1.5), col("gender", "Gender", 0.7),
            col("date_of_birth", "DOB", 1, "date"), col("mobile", "Mobile"), col("contractor_name", "Contractor", 1.5),
            col("unit_name", "Unit"), col("department", "Department"), col("designation", "Designation"),
            col("category", "Category"), col("date_of_joining", "DOJ", 1, "date"), col("work_order_number", "Work Order"),
            col("uan", "UAN"), col("esi_number", "ESI No"), col("status", "Status"), col("exit_date", "Exit", 1, "date")],
           employee_register, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("employee-deployment", "Employee Deployment Report", "Work order deployments (current and historical)",
           [col("employee_code", "Emp Code"), col("name", "Name", 1.5), col("contractor_name", "Contractor", 1.5),
            col("work_order_number", "Work Order"), col("unit_name", "Unit"), col("designation", "Designation"),
            col("from_date", "From", 1, "date"), col("to_date", "To", 1, "date"), col("status", "Status"),
            col("end_reason", "End Reason")],
           employee_deployment, ("unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("contractor-employee-strength", "Contractor-wise Employee Strength Report",
           "Active and deployed employees against work order and licensed manpower",
           [col("contractor_name", "Contractor", 2), col("unit_name", "Unit", 1.5),
            col("active_employees", "Active Employees", 1, "number"), col("deployed", "Deployed", 1, "number"),
            col("work_order_manpower", "WO Manpower", 1, "number"), col("licensed_manpower", "Licensed Manpower", 1, "number")],
           employee_strength, ("client_id", "legal_entity_id", "unit_id", "contractor_id")),
    Report("pending-approval", "Pending Approval Report", "Registrations, licences, renewals and documents awaiting review",
           [col("type", "Type", 1.2), col("reference", "Reference", 1.3), col("contractor_name", "Contractor", 1.6),
            col("item", "Item", 2), col("status", "Status"), col("submitted_at", "Submitted", 1, "datetime"),
            col("age_days", "Age (days)", 0.7, "number")],
           pending_approvals, ("client_id", "legal_entity_id", "unit_id", "contractor_id", "status"), "submitted_at"),
    Report("document-submission-status", "Document Submission Status Report", "Current documents and review status",
           DOC, document_status, ("unit_id", "contractor_id", "status", "date_from", "date_to")),
    Report("document-expiry", "Document Expiry Report", "Documents expiring within N days or already expired",
           DOC, document_expiry, ("unit_id", "contractor_id", "status", "days"), "expiry_date"),
    Report("contractor-activity", "Contractor Activity Report", "Audit trail of contractor-related actions",
           [col("created_at", "When", 1, "datetime"), col("contractor_name", "Contractor", 1.5), col("user", "User", 1.2),
            col("action", "Action"), col("entity_type", "Record"), col("entity_id", "ID", 0.5, "number"),
            col("summary", "Summary", 3)],
           contractor_activity, ("contractor_id", "status", "date_from", "date_to")),
]}

ALIASES = {"contractors": "contractor-master", "licences": "licence-register", "work-orders": "work-order-register",
           "employees": "employee-register", "documents": "document-submission-status"}


def get_report(key: str) -> Report:
    rep = REPORTS.get(ALIASES.get(key, key))
    if rep is None:
        raise NotFound("Report not found.")
    return rep


def catalogue() -> list[dict]:
    return [{"key": r.key, "title": r.title, "description": r.description, "columns": r.columns,
             "filters": list(r.filters)} for r in REPORTS.values()]


def _sort_key(v: Any):
    if v is None:
        return (1, "")
    if isinstance(v, (int, float)):
        return (0, v)
    if isinstance(v, datetime):
        return (0, v.isoformat())
    if isinstance(v, date):
        return (0, v.isoformat())
    return (0, str(v).lower())


# Report columns that hold lookup codes, shown (and exported) as their labels.
LOOKUP_COLUMNS = {
    "company_type": "COMPANY_TYPE", "licence_type": "LICENCE_TYPE", "work_order_type": "WORK_ORDER_TYPE",
    "department": "DEPARTMENT", "designation": "DESIGNATION", "category": "EMPLOYEE_CATEGORY", "shift": "SHIFT",
}


def _apply_lookup_labels(db: Session, rep: Report, rows: list[dict]) -> None:
    keys = {c["key"] for c in rep.columns} & LOOKUP_COLUMNS.keys()
    if not keys or not rows:
        return
    labels = {(lv.category, lv.code): lv.label for lv in db.scalars(
        select(LookupValue).where(LookupValue.category.in_({LOOKUP_COLUMNS[k] for k in keys})))}
    for r in rows:
        for k in keys:
            v = r.get(k)
            if v is not None:
                r[k] = labels.get((LOOKUP_COLUMNS[k], v), v)


def run(db: Session, ctx: UserContext, key: str, filters: dict, search: str | None, sort: str | None,
        order: str) -> tuple[Report, list[dict]]:
    rep = get_report(key)
    rows = rep.builder(db, ctx, filters)
    _apply_lookup_labels(db, rep, rows)
    if search:
        s = search.lower()
        keys = [c["key"] for c in rep.columns]
        rows = [r for r in rows if any(s in str(r.get(k) or "").lower() for k in keys)]
    if sort not in {c["key"] for c in rep.columns}:
        sort, order = rep.default_sort, "asc"
    if sort:
        rows.sort(key=lambda r: _sort_key(r.get(sort)), reverse=(order == "desc"))
    return rep, rows
