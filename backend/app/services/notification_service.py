"""Centralised notifications: in-app rows (deduplicated) + optional email copies."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models import ContractorClientMapping, Notification, User
from app.models.enums import UserType
from app.services import email_service
from app.services.settings_service import get_setting


class Event:
    CONTRACTOR_SUBMITTED = "contractor.submitted"
    CONTRACTOR_APPROVED = "contractor.approved"
    CONTRACTOR_REJECTED = "contractor.rejected"
    CONTRACTOR_STATUS = "contractor.status_changed"
    LICENCE_SUBMITTED = "licence.submitted"
    LICENCE_APPROVED = "licence.approved"
    LICENCE_REJECTED = "licence.rejected"
    LICENCE_EXPIRING = "licence.expiring"
    LICENCE_EXPIRED = "licence.expired"
    RENEWAL_SUBMITTED = "licence.renewal_submitted"
    RENEWAL_APPROVED = "licence.renewal_approved"
    RENEWAL_REJECTED = "licence.renewal_rejected"
    WORK_ORDER_ASSIGNED = "work_order.assigned"
    WORK_ORDER_ACKNOWLEDGED = "work_order.acknowledged"
    WORK_ORDER_EXPIRING = "work_order.expiring"
    WORK_ORDER_EXTENDED = "work_order.extended"
    EMPLOYEE_REGISTERED = "employee.registered"
    DOCUMENT_SUBMITTED = "document.submitted"
    DOCUMENT_APPROVED = "document.approved"
    DOCUMENT_REJECTED = "document.rejected"
    DOCUMENT_EXPIRING = "document.expiring"

    ALL = [
        CONTRACTOR_SUBMITTED, CONTRACTOR_APPROVED, CONTRACTOR_REJECTED, CONTRACTOR_STATUS,
        LICENCE_SUBMITTED, LICENCE_APPROVED, LICENCE_REJECTED, LICENCE_EXPIRING, LICENCE_EXPIRED,
        RENEWAL_SUBMITTED, RENEWAL_APPROVED, RENEWAL_REJECTED, WORK_ORDER_ASSIGNED,
        WORK_ORDER_ACKNOWLEDGED, WORK_ORDER_EXPIRING, WORK_ORDER_EXTENDED, EMPLOYEE_REGISTERED,
        DOCUMENT_SUBMITTED, DOCUMENT_APPROVED, DOCUMENT_REJECTED, DOCUMENT_EXPIRING,
    ]


def contractor_users(db: Session, contractor_id: int) -> list[User]:
    return list(
        db.scalars(
            select(User).where(
                User.contractor_id == contractor_id,
                User.user_type == UserType.CONTRACTOR,
                User.is_active.is_(True),
                User.is_deleted.is_(False),
            )
        )
    )


def clms_users_with(
    db: Session, permission: str, unit_ids: Iterable[int] | None = None
) -> list[User]:
    """CLMS users holding `permission` whose data scope covers any of `unit_ids`."""
    from app.core.deps import UserContext

    users = db.scalars(
        select(User).where(
            User.user_type == UserType.CLMS, User.is_active.is_(True), User.is_deleted.is_(False)
        )
    )
    wanted = set(unit_ids or [])
    out = []
    for u in users:
        if not any(p.code == permission for r in u.roles for p in r.permissions):
            continue
        if u.all_units_access or not wanted:
            out.append(u)
            continue
        allowed = UserContext(user=u, db=db).allowed_unit_ids
        if allowed is None or allowed & wanted:
            out.append(u)
    return out


def contractor_unit_ids(db: Session, contractor_id: int) -> list[int]:
    return list(
        db.scalars(
            select(ContractorClientMapping.unit_id).where(
                ContractorClientMapping.contractor_id == contractor_id
            )
        )
    )


def _email_enabled(db: Session, event: str) -> bool:
    if not get_setting(db, "notifications.email_enabled"):
        return False
    events = get_setting(db, "notifications.email_events") or []
    return "*" in events or event in events


def notify(
    db: Session,
    users: Iterable[User],
    event: str,
    title: str,
    message: str,
    *,
    severity: str = "info",
    entity_type: str | None = None,
    entity_id: int | None = None,
    link: str | None = None,
    contractor_id: int | None = None,
    dedup_key: str | None = None,
) -> int:
    """Create one notification per user. With dedup_key, an existing (user, key) is skipped,
    so scheduled alerts are never duplicated. Returns the number created."""
    send_mail = _email_enabled(db, event)
    created = 0
    seen: set[int] = set()
    for u in users:
        if u.id in seen:
            continue
        seen.add(u.id)
        if dedup_key and db.scalar(
            select(Notification.id).where(
                Notification.user_id == u.id, Notification.dedup_key == dedup_key
            )
        ):
            continue
        n = Notification(
            user_id=u.id,
            contractor_id=contractor_id,
            event=event,
            title=title[:200],
            message=message,
            severity=severity,
            entity_type=entity_type,
            entity_id=entity_id,
            link=link,
            dedup_key=dedup_key,
            created_at=utcnow(),
        )
        n.email_status = (
            email_service.queue_email(db, u.email, f"[CLMS Portal] {title}", message)
            if send_mail
            else "SKIPPED"
        )
        db.add(n)
        created += 1
    db.flush()
    return created
