"""Contractor employees: registration with eligibility / duplicate / deployment validation,
work-order transfers, exit, activation and history."""

from __future__ import annotations

import hashlib
import hmac
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext
from app.core.exceptions import BusinessRuleViolation, Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import mask_value, utcnow
from app.db.base import expire_refs
from app.models import (
    AuditLog,
    ContractorClientMapping,
    Employee,
    EmployeeWorkOrderMapping,
    WorkOrder,
)
from app.models.enums import DocumentEntity, EmployeeStatus
from app.schemas.employee import EmployeeIn, EmployeeOut, EmployeeUpdate
from app.services import audit_service, document_service, notification_service, work_order_service
from app.services.contractor_service import require_active
from app.services.notification_service import Event
from app.services.settings_service import get_setting
from app.utils.dates import today

SENSITIVE = ("uan", "esi_number", "id_proof_number")


def _hmac(value: str) -> str:
    return hmac.new(get_settings().secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()


def identity_hash(name: str, dob: date, mobile: str | None, father: str | None) -> str:
    third = mobile or (father or "").strip().lower()
    return _hmac(f"{' '.join(name.lower().split())}|{dob.isoformat()}|{third}")


def uan_hash(uan: str | None) -> str | None:
    return _hmac(f"uan|{uan}") if uan else None


def to_out(db: Session, ctx: UserContext, e: Employee, warnings: list[str] | None = None) -> dict:
    expire_refs(db, e)
    data = EmployeeOut.model_validate(e).model_dump()
    if not ctx.has("employee:view_sensitive"):
        for f in SENSITIVE:
            data[f] = mask_value(data[f])
    missing = document_service.missing_mandatory(db, DocumentEntity.EMPLOYEE, e.id)
    data["missing_documents"] = [c.name for c in missing]
    data["documents_complete"] = not missing
    data["warnings"] = warnings or []
    return data


def get_employee(db: Session, ctx: UserContext, employee_id: int) -> Employee:
    e = db.get(Employee, employee_id)
    if e is None or e.is_deleted:
        raise NotFound("Employee not found.")
    ctx.ensure_record(e.contractor_id, e.unit_id)
    return e


def list_stmt(ctx: UserContext, *, status=None, contractor_id=None, client_id=None, legal_entity_id=None,
              unit_id=None, work_order_id=None, department=None, designation=None, search=None):
    stmt = select(Employee).where(Employee.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, Employee.contractor_id, Employee.unit_id)
    if status:
        stmt = stmt.where(Employee.status.in_(status.split(",")))
    for col, val in ((Employee.contractor_id, contractor_id), (Employee.client_id, client_id),
                     (Employee.legal_entity_id, legal_entity_id), (Employee.unit_id, unit_id),
                     (Employee.current_work_order_id, work_order_id), (Employee.department, department),
                     (Employee.designation, designation)):
        if val:
            stmt = stmt.where(col == val)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(Employee.name.ilike(like), Employee.employee_code.ilike(like),
                              Employee.mobile.ilike(like)))
    return stmt


# ---------- validation ----------
def validate_dates(db: Session, dob: date, doj: date) -> list[dict]:
    errors = []
    min_age = get_setting(db, "employee.min_age_years")
    max_future = get_setting(db, "employee.max_future_joining_days")
    if dob >= today():
        errors.append({"field": "date_of_birth", "message": "Date of birth must be in the past"})
    elif dob + relativedelta(years=min_age) > doj:
        errors.append({"field": "date_of_birth", "message": f"Employee must be at least {min_age} years old on the joining date"})
    if dob + relativedelta(years=80) < doj:
        errors.append({"field": "date_of_birth", "message": "Date of birth is not plausible"})
    if doj > today() + timedelta(days=max_future):
        errors.append({"field": "date_of_joining", "message": f"Joining date cannot be more than {max_future} days ahead"})
    return errors


def find_duplicates(db: Session, contractor_id: int, code: str, ident: str, uan_h: str | None,
                    exclude_id: int | None = None) -> list[dict]:
    errors = []
    base = select(Employee).where(Employee.is_deleted.is_(False))
    if exclude_id:
        base = base.where(Employee.id != exclude_id)
    if db.scalar(base.where(Employee.contractor_id == contractor_id, Employee.employee_code == code).limit(1)):
        errors.append({"field": "employee_code", "message": "Employee code already exists"})
    live = base.where(Employee.status != EmployeeStatus.EXITED)
    if uan_h and db.scalar(live.where(Employee.uan_hash == uan_h).limit(1)):
        errors.append({"field": "uan", "message": "An active employee with this UAN is already registered"})
    if db.scalar(live.where(Employee.identity_hash == ident).limit(1)):
        errors.append({"field": "name", "message": "An active employee with the same name, date of birth and mobile is already registered"})
    return errors


def _resolve_org(db: Session, contractor_id: int, data, wo: WorkOrder | None) -> tuple[int | None, int | None, int | None]:
    if wo is not None:
        return wo.client_id, wo.legal_entity_id, wo.unit_id
    if data.unit_id is None:
        return None, None, None
    m = db.scalar(select(ContractorClientMapping).where(ContractorClientMapping.contractor_id == contractor_id,
                                                        ContractorClientMapping.unit_id == data.unit_id))
    if m is None:
        raise ValidationFailed("The unit is not mapped to your contractor registration.",
                               details=[{"field": "unit_id", "message": "Unit not mapped to contractor"}])
    return m.client_id, m.legal_entity_id, m.unit_id


def _work_order(db: Session, contractor_id: int, wo_id: int | None) -> WorkOrder | None:
    if not wo_id:
        return None
    wo = db.get(WorkOrder, wo_id)
    if wo is None or wo.is_deleted or wo.contractor_id != contractor_id:
        raise ValidationFailed("Work order not found.", details=[{"field": "work_order_id", "message": "Invalid work order"}])
    return wo


def _documents_gate(db: Session, employee_id: int | None) -> list[str]:
    """Missing mandatory documents: a warning, or a blocking error when configured."""
    missing = document_service.missing_mandatory(db, DocumentEntity.EMPLOYEE, employee_id) if employee_id else \
        document_service.missing_mandatory(db, DocumentEntity.EMPLOYEE, -1)
    if not missing:
        return []
    names = [c.name for c in missing]
    if get_setting(db, "employee.block_deployment_without_documents"):
        raise BusinessRuleViolation("Upload the mandatory employee documents before deployment: " + ", ".join(names) + ".",
                                    code="documents_missing")
    return [f"Mandatory documents pending: {', '.join(names)}"]


def _deploy(db: Session, ctx: UserContext, e: Employee, wo: WorkOrder, from_date: date, remarks: str | None) -> None:
    db.add(EmployeeWorkOrderMapping(employee_id=e.id, work_order_id=wo.id, contractor_id=e.contractor_id,
                                    unit_id=wo.unit_id, from_date=from_date, is_current=True, remarks=remarks,
                                    created_by=ctx.id))
    e.current_work_order_id = wo.id
    e.client_id, e.legal_entity_id, e.unit_id = wo.client_id, wo.legal_entity_id, wo.unit_id


def _end_deployment(db: Session, e: Employee, end: date, reason: str) -> None:
    for m in db.scalars(select(EmployeeWorkOrderMapping).where(EmployeeWorkOrderMapping.employee_id == e.id,
                                                               EmployeeWorkOrderMapping.is_current.is_(True))):
        m.is_current = False
        m.to_date = max(end, m.from_date)
        m.end_reason = reason
    e.current_work_order_id = None


# ---------- writes ----------
def create(db: Session, ctx: UserContext, data: EmployeeIn, commit: bool = True,
           pending_wo: int = 0, pending_unit: int = 0) -> tuple[Employee, list[str]]:
    if not ctx.is_contractor:
        raise Forbidden("Employees are registered by contractor users.")
    contractor_id = ctx.contractor_id
    require_active(db, contractor_id)
    errors = validate_dates(db, data.date_of_birth, data.date_of_joining)
    ident = identity_hash(data.name, data.date_of_birth, data.mobile, data.father_spouse_name)
    errors += find_duplicates(db, contractor_id, data.employee_code, ident, uan_hash(data.uan))
    if errors:
        raise (Conflict if any("already" in e["message"] for e in errors) else ValidationFailed)(
            "Employee details failed validation.", details=errors)
    wo = _work_order(db, contractor_id, data.work_order_id)
    client_id, le_id, unit_id = _resolve_org(db, contractor_id, data, wo)
    warnings: list[str] = []
    if wo is not None:
        work_order_service.check_deployment(db, contractor_id, wo, data.date_of_joining, 1, pending_wo, pending_unit)
        warnings = _documents_gate(db, None)
    fields = data.model_dump(exclude={"work_order_id", "client_id", "legal_entity_id", "unit_id"})
    if fields.get("email"):
        fields["email"] = str(fields["email"]).lower()
    e = Employee(contractor_id=contractor_id, client_id=client_id, legal_entity_id=le_id, unit_id=unit_id,
                 status=EmployeeStatus.ACTIVE, identity_hash=ident, uan_hash=uan_hash(data.uan),
                 created_by=ctx.id, **fields)
    db.add(e)
    db.flush()
    if wo is not None:
        _deploy(db, ctx, e, wo, data.date_of_joining, "Initial deployment")
    audit_service.log(db, ctx, "CREATED", "employee", e.id, f"Employee {e.employee_code} {e.name} registered",
                      contractor_id=contractor_id)
    if commit:
        notification_service.notify(
            db, notification_service.contractor_users(db, contractor_id), Event.EMPLOYEE_REGISTERED,
            "Employee registered", f"{e.name} ({e.employee_code}) was registered"
            + (f" and deployed on work order {wo.work_order_number}." if wo else "."),
            severity="success", entity_type="employee", entity_id=e.id, link=f"/employees/{e.id}",
            contractor_id=contractor_id)
        db.commit()
    return e, warnings


def update(db: Session, ctx: UserContext, employee_id: int, data: EmployeeUpdate) -> Employee:
    e = get_employee(db, ctx, employee_id)
    if not ctx.is_contractor:
        raise Forbidden("Employees are edited by contractor users.")
    if e.status == EmployeeStatus.EXITED:
        raise BusinessRuleViolation("Exited employees cannot be edited.")
    errors = validate_dates(db, data.date_of_birth, data.date_of_joining)
    ident = identity_hash(data.name, data.date_of_birth, data.mobile, data.father_spouse_name)
    new_uan = data.uan if data.uan is not None else e.uan
    errors += find_duplicates(db, e.contractor_id, data.employee_code, ident, uan_hash(new_uan), exclude_id=e.id)
    if errors:
        raise (Conflict if any("already" in x["message"] for x in errors) else ValidationFailed)(
            "Employee details failed validation.", details=errors)
    if data.unit_id and data.unit_id != e.unit_id:
        if e.current_work_order_id:
            raise BusinessRuleViolation("Use transfer to move a deployed employee to another unit.")
        e.client_id, e.legal_entity_id, e.unit_id = _resolve_org(db, e.contractor_id, data, None)
    before = audit_service.snapshot(e)
    for k, val in data.model_dump(exclude={"client_id", "legal_entity_id", "unit_id"}).items():
        if k in SENSITIVE and val is None:
            continue  # masked value not re-sent: keep stored
        setattr(e, k, str(val).lower() if k == "email" and val else val)
    e.identity_hash = ident
    e.uan_hash = uan_hash(e.uan)
    e.updated_by = ctx.id
    db.flush()
    audit_service.log(db, ctx, "UPDATED", "employee", e.id, f"Employee {e.employee_code} updated",
                      audit_service.diff(before, audit_service.snapshot(e)), contractor_id=e.contractor_id)
    db.commit()
    return e


def transfer(db: Session, ctx: UserContext, employee_id: int, work_order_id: int, from_date: date,
             remarks: str | None) -> tuple[Employee, list[str]]:
    e = get_employee(db, ctx, employee_id)
    if not ctx.is_contractor:
        raise Forbidden("Transfers are made by contractor users.")
    if e.status != EmployeeStatus.ACTIVE:
        raise BusinessRuleViolation("Only active employees can be deployed or transferred.")
    if e.current_work_order_id == work_order_id:
        raise BusinessRuleViolation("The employee is already deployed on this work order.")
    if from_date < e.date_of_joining:
        raise ValidationFailed("Deployment date cannot be before the joining date.",
                               details=[{"field": "from_date", "message": "Before joining date"}])
    wo = _work_order(db, e.contractor_id, work_order_id)
    same_unit = e.unit_id == wo.unit_id and e.current_work_order_id is not None
    work_order_service.check_deployment(db, e.contractor_id, wo, from_date, 1, 0, -1 if same_unit else 0)
    warnings = _documents_gate(db, e.id)
    old = e.work_order_number
    _end_deployment(db, e, from_date - timedelta(days=1), "TRANSFER")
    _deploy(db, ctx, e, wo, from_date, remarks)
    audit_service.log(db, ctx, "TRANSFERRED", "employee", e.id,
                      f"{e.employee_code} {'transferred from ' + old if old else 'deployed'} to {wo.work_order_number}",
                      contractor_id=e.contractor_id)
    db.commit()
    return e, warnings


def exit_employee(db: Session, ctx: UserContext, employee_id: int, exit_date: date, reason: str) -> Employee:
    e = get_employee(db, ctx, employee_id)
    if not ctx.is_contractor:
        raise Forbidden("Employee exits are recorded by contractor users.")
    if e.status == EmployeeStatus.EXITED:
        raise BusinessRuleViolation("Employee has already exited.")
    if exit_date < e.date_of_joining:
        raise ValidationFailed("Exit date cannot be before the joining date.",
                               details=[{"field": "exit_date", "message": "Before joining date"}])
    _end_deployment(db, e, exit_date, "EXIT")
    e.status = EmployeeStatus.EXITED
    e.exit_date = exit_date
    e.exit_reason = reason
    audit_service.log(db, ctx, "EXITED", "employee", e.id, f"{e.employee_code} exited on {exit_date}: {reason}",
                      contractor_id=e.contractor_id)
    db.commit()
    return e


def set_active(db: Session, ctx: UserContext, employee_id: int, active: bool, remarks: str | None) -> Employee:
    e = get_employee(db, ctx, employee_id)
    if not ctx.is_contractor:
        raise Forbidden("Employee status is managed by contractor users.")
    if e.status == EmployeeStatus.EXITED:
        raise BusinessRuleViolation("Exited employees cannot be re-activated. Register a new joining instead.")
    if active == (e.status == EmployeeStatus.ACTIVE):
        raise BusinessRuleViolation(f"Employee is already {'active' if active else 'inactive'}.")
    if active:
        ident_clash = find_duplicates(db, e.contractor_id, e.employee_code, e.identity_hash or "", e.uan_hash,
                                      exclude_id=e.id)
        if [x for x in ident_clash if x["field"] != "employee_code"]:
            raise Conflict("Another active employee with the same identity exists.", details=ident_clash)
        e.status = EmployeeStatus.ACTIVE
    else:
        _end_deployment(db, e, today(), "DEACTIVATED")
        e.status = EmployeeStatus.INACTIVE
    audit_service.log(db, ctx, "ACTIVATED" if active else "DEACTIVATED", "employee", e.id,
                      f"{e.employee_code} {'activated' if active else 'deactivated'}"
                      + (f": {remarks}" if remarks else ""), contractor_id=e.contractor_id)
    db.commit()
    return e


def delete(db: Session, ctx: UserContext, employee_id: int) -> None:
    e = get_employee(db, ctx, employee_id)
    if e.current_work_order_id or db.scalar(select(EmployeeWorkOrderMapping.id).where(
            EmployeeWorkOrderMapping.employee_id == e.id).limit(1)):
        raise BusinessRuleViolation("Employees with deployment history cannot be deleted; use exit instead.")
    e.is_deleted = True
    e.deleted_at = utcnow()
    audit_service.log(db, ctx, "DELETED", "employee", e.id, f"{e.employee_code} deleted", contractor_id=e.contractor_id)
    db.commit()


def history(db: Session, ctx: UserContext, employee_id: int) -> dict:
    e = get_employee(db, ctx, employee_id)
    events = db.scalars(select(AuditLog).where(AuditLog.entity_type == "employee", AuditLog.entity_id == e.id)
                        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()))
    return {
        "deployments": sorted(e.deployments, key=lambda m: (m.from_date, m.id), reverse=True),
        "events": [{"id": x.id, "action": x.action, "summary": x.summary, "username": x.username,
                    "created_at": x.created_at} for x in events],
    }
