"""Work orders: CREATED → ASSIGNED → ACKNOWLEDGED → ACTIVE → COMPLETED | CLOSED,
with extensions, manpower tracking and the deployment eligibility rules."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.core.exceptions import BusinessRuleViolation, Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.db.base import expire_refs
from app.models import (
    Contractor,
    ContractorClientMapping,
    Employee,
    EmployeeWorkOrderMapping,
    LegalEntity,
    Unit,
    WorkOrder,
    WorkOrderAssignment,
    WorkOrderExtension,
)
from app.models.enums import ContractorStatus, EmployeeStatus
from app.models.enums import WorkOrderStatus as WS
from app.schemas.work_order import ExtendIn, WorkOrderDetail, WorkOrderIn, WorkOrderOut
from app.services import audit_service, licence_service, notification_service
from app.services.notification_service import Event
from app.services.settings_service import get_setting
from app.utils.dates import days_until, today, validity

LIVE = (WS.ASSIGNED, WS.ACKNOWLEDGED, WS.ACTIVE)


def deployed_count(db: Session, work_order_id: int) -> int:
    return db.scalar(select(func.count(EmployeeWorkOrderMapping.id)).join(
        Employee, Employee.id == EmployeeWorkOrderMapping.employee_id).where(
        EmployeeWorkOrderMapping.work_order_id == work_order_id, EmployeeWorkOrderMapping.is_current.is_(True),
        Employee.status == EmployeeStatus.ACTIVE, Employee.is_deleted.is_(False))) or 0


def to_out(db: Session, wo: WorkOrder, detail: bool = False) -> dict:
    expire_refs(db, wo)
    data = (WorkOrderDetail if detail else WorkOrderOut).model_validate(wo).model_dump()
    n = deployed_count(db, wo.id)
    data["deployed_count"] = n
    data["available_positions"] = max(0, wo.approved_manpower - n)
    data["validity"] = validity(wo.end_date, get_setting(db, "validity.expiring_window_days"), wo.start_date)
    data["days_to_expiry"] = days_until(wo.end_date)
    data["extension_count"] = len(wo.extensions)
    cur = next((a for a in wo.assignments if a.is_current), None)
    data["acknowledged_at"] = cur.acknowledged_at if cur else None
    return data


def get_work_order(db: Session, ctx: UserContext, wo_id: int) -> WorkOrder:
    wo = db.get(WorkOrder, wo_id)
    if wo is None or wo.is_deleted:
        raise NotFound("Work order not found.")
    if ctx.is_contractor:
        if wo.contractor_id != ctx.contractor_id or wo.status == WS.CREATED:
            raise NotFound("Work order not found.")
    else:
        ctx.ensure_unit(wo.unit_id)
    return wo


def list_stmt(ctx: UserContext, *, status=None, contractor_id=None, client_id=None, legal_entity_id=None,
              unit_id=None, validity_status=None, date_from=None, date_to=None, search=None):
    stmt = select(WorkOrder).where(WorkOrder.is_deleted.is_(False))
    stmt = ctx.scope_contractor_column(stmt, WorkOrder.contractor_id, WorkOrder.unit_id)
    if ctx.is_contractor:
        stmt = stmt.where(WorkOrder.status != WS.CREATED)
    if status:
        stmt = stmt.where(WorkOrder.status.in_(status.split(",")))
    for col, val in ((WorkOrder.contractor_id, contractor_id), (WorkOrder.client_id, client_id),
                     (WorkOrder.legal_entity_id, legal_entity_id), (WorkOrder.unit_id, unit_id)):
        if val:
            stmt = stmt.where(col == val)
    t = today()
    if validity_status == "EXPIRED":
        stmt = stmt.where(WorkOrder.end_date < t, WorkOrder.status.in_(LIVE))
    elif validity_status == "EXPIRING":
        from datetime import timedelta
        stmt = stmt.where(WorkOrder.end_date >= t, WorkOrder.end_date <= t + timedelta(days=30),
                          WorkOrder.status.in_(LIVE))
    elif validity_status == "CURRENT":
        stmt = stmt.where(WorkOrder.end_date >= t, WorkOrder.status.in_(LIVE))
    elif validity_status == "HISTORICAL":
        stmt = stmt.where(or_(WorkOrder.status.in_([WS.COMPLETED, WS.CLOSED]), WorkOrder.end_date < t))
    if date_from:
        stmt = stmt.where(WorkOrder.end_date >= date_from)
    if date_to:
        stmt = stmt.where(WorkOrder.start_date <= date_to)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(WorkOrder.work_order_number.ilike(like), WorkOrder.work_description.ilike(like),
                              WorkOrder.department.ilike(like)))
    return stmt


def _validate_org(db: Session, ctx: UserContext, data: WorkOrderIn) -> None:
    unit = db.get(Unit, data.unit_id)
    le = db.get(LegalEntity, data.legal_entity_id)
    if not unit or not le or unit.legal_entity_id != le.id or le.client_id != data.client_id:
        raise ValidationFailed("Client, legal entity and unit do not match.",
                               details=[{"field": "unit_id", "message": "Invalid client / unit combination"}])
    ctx.ensure_unit(data.unit_id)


def _validate_contractor(db: Session, contractor_id: int, unit_id: int) -> Contractor:
    c = db.get(Contractor, contractor_id)
    if c is None or c.is_deleted or c.status != ContractorStatus.ACTIVE:
        raise BusinessRuleViolation("Work orders can be assigned only to active contractors.",
                                    details=[{"field": "contractor_id", "message": "Contractor is not active"}])
    if not db.scalar(select(ContractorClientMapping.id).where(ContractorClientMapping.contractor_id == c.id,
                                                              ContractorClientMapping.unit_id == unit_id)):
        raise BusinessRuleViolation("The contractor is not mapped to this unit.",
                                    details=[{"field": "contractor_id", "message": "Not mapped to the unit"}])
    return c


def _assign(db: Session, ctx: UserContext, wo: WorkOrder, contractor_id: int) -> None:
    c = _validate_contractor(db, contractor_id, wo.unit_id)
    for a in wo.assignments:
        a.is_current = False
    db.add(WorkOrderAssignment(work_order_id=wo.id, contractor_id=c.id, assigned_at=utcnow(), assigned_by=ctx.id))
    wo.contractor_id = c.id
    wo.status = WS.ASSIGNED
    audit_service.log(db, ctx, "ASSIGNED", "work_order", wo.id, f"{wo.work_order_number} assigned to {c.name}",
                      contractor_id=c.id)
    notification_service.notify(
        db, notification_service.contractor_users(db, c.id), Event.WORK_ORDER_ASSIGNED,
        f"New work order assigned: {wo.work_order_number}",
        f"Work order {wo.work_order_number} at {wo.unit.name} ({wo.start_date:%d-%b-%Y} to {wo.end_date:%d-%b-%Y}, "
        f"{wo.approved_manpower} manpower) has been assigned to you. Please acknowledge it.",
        entity_type="work_order", entity_id=wo.id, link=f"/work-orders/{wo.id}", contractor_id=c.id)


def create(db: Session, ctx: UserContext, data: WorkOrderIn) -> WorkOrder:
    if ctx.is_contractor:
        raise Forbidden("Work orders are created by CLMS users.")
    _validate_org(db, ctx, data)
    if db.scalar(select(WorkOrder.id).where(func.upper(WorkOrder.work_order_number) == data.work_order_number.upper())):
        raise Conflict("Work order number already exists.",
                       details=[{"field": "work_order_number", "message": "Already exists"}])
    wo = WorkOrder(**data.model_dump(exclude={"contractor_id"}), original_end_date=data.end_date,
                   status=WS.CREATED, created_by=ctx.id)
    db.add(wo)
    db.flush()
    audit_service.log(db, ctx, "CREATED", "work_order", wo.id, f"Work order {wo.work_order_number} created")
    if data.contractor_id:
        db.refresh(wo)
        _assign(db, ctx, wo, data.contractor_id)
    db.commit()
    return wo


def update(db: Session, ctx: UserContext, wo_id: int, data: WorkOrderIn) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    if ctx.is_contractor:
        raise Forbidden("Work orders are edited by CLMS users.")
    if wo.status not in (WS.CREATED, WS.ASSIGNED):
        raise BusinessRuleViolation("Only work orders not yet acknowledged can be edited. Use extension instead.")
    _validate_org(db, ctx, data)
    if db.scalar(select(WorkOrder.id).where(func.upper(WorkOrder.work_order_number) == data.work_order_number.upper(),
                                            WorkOrder.id != wo.id)):
        raise Conflict("Work order number already exists.")
    before = audit_service.snapshot(wo)
    for k, v in data.model_dump(exclude={"contractor_id"}).items():
        setattr(wo, k, v)
    wo.original_end_date = data.end_date
    wo.updated_by = ctx.id
    db.flush()
    audit_service.log(db, ctx, "UPDATED", "work_order", wo.id, f"Work order {wo.work_order_number} updated",
                      audit_service.diff(before, audit_service.snapshot(wo)), contractor_id=wo.contractor_id)
    if data.contractor_id and data.contractor_id != wo.contractor_id:
        _assign(db, ctx, wo, data.contractor_id)
    db.commit()
    return wo


def assign(db: Session, ctx: UserContext, wo_id: int, contractor_id: int) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    if wo.status not in (WS.CREATED, WS.ASSIGNED):
        raise BusinessRuleViolation("Work order can be (re)assigned only before acknowledgement.")
    _assign(db, ctx, wo, contractor_id)
    db.commit()
    return wo


def acknowledge(db: Session, ctx: UserContext, wo_id: int, remarks: str | None) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    if not ctx.is_contractor:
        raise Forbidden("Only the assigned contractor can acknowledge a work order.")
    if wo.status != WS.ASSIGNED:
        raise BusinessRuleViolation(f"Work order cannot be acknowledged in status {wo.status}.")
    if wo.end_date < today():
        raise BusinessRuleViolation("This work order has already ended.")
    cur = next((a for a in wo.assignments if a.is_current), None)
    if cur:
        cur.acknowledged_at = utcnow()
        cur.acknowledged_by = ctx.id
        cur.acknowledgement_remarks = remarks
    wo.status = WS.ACTIVE if wo.start_date <= today() else WS.ACKNOWLEDGED
    audit_service.log(db, ctx, "ACKNOWLEDGED", "work_order", wo.id, f"{wo.work_order_number} acknowledged",
                      contractor_id=wo.contractor_id)
    notification_service.notify(
        db, notification_service.clms_users_with(db, "work_order:edit", [wo.unit_id]), Event.WORK_ORDER_ACKNOWLEDGED,
        f"Work order acknowledged: {wo.work_order_number}",
        f"{wo.contractor_name} acknowledged work order {wo.work_order_number}." + (f" Remarks: {remarks}" if remarks else ""),
        severity="success", entity_type="work_order", entity_id=wo.id, link=f"/work-orders/{wo.id}",
        contractor_id=wo.contractor_id)
    db.commit()
    return wo


def activate(db: Session, ctx: UserContext, wo_id: int) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    if wo.status != WS.ACKNOWLEDGED:
        raise BusinessRuleViolation("Only acknowledged work orders can be activated.")
    wo.status = WS.ACTIVE
    audit_service.log(db, ctx, "ACTIVATED", "work_order", wo.id, f"{wo.work_order_number} activated",
                      contractor_id=wo.contractor_id)
    db.commit()
    return wo


def extend(db: Session, ctx: UserContext, wo_id: int, data: ExtendIn) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    if wo.status not in LIVE:
        raise BusinessRuleViolation(f"Work order cannot be extended in status {wo.status}.")
    if data.new_end_date <= wo.end_date:
        raise ValidationFailed("The new end date must be after the current end date.",
                               details=[{"field": "new_end_date", "message": "Must be later than current end date"}])
    new_mp = data.new_approved_manpower or wo.approved_manpower
    n = deployed_count(db, wo.id)
    if new_mp < n:
        raise BusinessRuleViolation(f"Approved manpower cannot be lower than the {n} employees already deployed.")
    db.add(WorkOrderExtension(work_order_id=wo.id, previous_end_date=wo.end_date, new_end_date=data.new_end_date,
                              previous_manpower=wo.approved_manpower, new_manpower=new_mp, reason=data.reason,
                              extended_by=ctx.id, extended_at=utcnow()))
    old_end = wo.end_date
    wo.end_date = data.new_end_date
    wo.approved_manpower = new_mp
    wo.updated_by = ctx.id
    audit_service.log(db, ctx, "EXTENDED", "work_order", wo.id,
                      f"{wo.work_order_number} extended {old_end} → {wo.end_date}", contractor_id=wo.contractor_id)
    if wo.contractor_id:
        notification_service.notify(
            db, notification_service.contractor_users(db, wo.contractor_id), Event.WORK_ORDER_EXTENDED,
            f"Work order extended: {wo.work_order_number}",
            f"Work order {wo.work_order_number} has been extended to {wo.end_date:%d-%b-%Y} "
            f"(approved manpower {new_mp}). Reason: {data.reason}",
            severity="success", entity_type="work_order", entity_id=wo.id, link=f"/work-orders/{wo.id}",
            contractor_id=wo.contractor_id)
    db.commit()
    return wo


def finish(db: Session, ctx: UserContext, wo_id: int, closed: bool, remarks: str | None) -> WorkOrder:
    wo = get_work_order(db, ctx, wo_id)
    allowed = (*LIVE, WS.COMPLETED) if closed else LIVE
    if wo.status not in allowed:
        raise BusinessRuleViolation(f"Work order cannot be {'closed' if closed else 'completed'} in status {wo.status}.")
    n = deployed_count(db, wo.id)
    if n:
        raise BusinessRuleViolation(f"{n} employee(s) are still deployed. Transfer or exit them first.")
    wo.status = WS.CLOSED if closed else WS.COMPLETED
    wo.remarks = remarks or wo.remarks
    audit_service.log(db, ctx, wo.status, "work_order", wo.id, f"{wo.work_order_number} {wo.status.lower()}"
                      + (f": {remarks}" if remarks else ""), contractor_id=wo.contractor_id)
    db.commit()
    return wo


def delete(db: Session, ctx: UserContext, wo_id: int) -> None:
    wo = get_work_order(db, ctx, wo_id)
    if wo.status != WS.CREATED:
        raise BusinessRuleViolation("Only unassigned work orders can be deleted.")
    wo.is_deleted = True
    wo.deleted_at = utcnow()
    audit_service.log(db, ctx, "DELETED", "work_order", wo.id, f"{wo.work_order_number} deleted")
    db.commit()


# ---------- deployment eligibility ----------
def check_deployment(db: Session, contractor_id: int, wo: WorkOrder, on: date, additional: int = 1,
                     pending_wo: int = 0, pending_unit: int = 0) -> None:
    """Raise if `additional` more employees cannot be deployed against `wo` on date `on`.
    `pending_*` count rows already accepted earlier in the same bulk import."""
    c = db.get(Contractor, contractor_id)
    if c is None or c.status != ContractorStatus.ACTIVE:
        raise BusinessRuleViolation("The contractor is not active; employees cannot be deployed.")
    if wo.contractor_id != contractor_id:
        raise BusinessRuleViolation("The work order is not assigned to this contractor.",
                                    details=[{"field": "work_order_id", "message": "Not assigned to you"}])
    if wo.status == WS.ACKNOWLEDGED and wo.start_date <= today():
        wo.status = WS.ACTIVE
    if wo.status != WS.ACTIVE:
        raise BusinessRuleViolation(f"Employees can be deployed only against active work orders (status {wo.status}).",
                                    details=[{"field": "work_order_id", "message": "Work order not active"}],
                                    code="work_order_invalid")
    if wo.end_date < today():
        raise BusinessRuleViolation("The work order has expired; new deployments are not allowed.",
                                    details=[{"field": "work_order_id", "message": "Work order expired"}],
                                    code="work_order_invalid")
    if on < wo.start_date or on > wo.end_date:
        raise BusinessRuleViolation(
            f"Deployment date must be within the work order period ({wo.start_date} to {wo.end_date}).",
            details=[{"field": "date_of_joining", "message": "Outside the work order period"}])
    n = deployed_count(db, wo.id) + pending_wo
    if n + additional > wo.approved_manpower:
        raise BusinessRuleViolation(
            f"Approved manpower for work order {wo.work_order_number} is {wo.approved_manpower}; {n} already deployed.",
            details=[{"field": "work_order_id", "message": "Approved manpower limit reached"}],
            code="manpower_exceeded")
    licence_service.check_deployment(db, contractor_id, wo.unit_id, additional + pending_unit)
