from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update

from app.core.deps import UserContext, get_current_context
from app.core.exceptions import NotFound
from app.core.security import utcnow
from app.models import Notification
from app.schemas.common import Message, ORMModel, Page
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationOut(ORMModel):
    id: int
    event: str
    title: str
    message: str
    severity: str
    entity_type: str | None
    entity_id: int | None
    link: str | None
    is_read: bool
    read_at: datetime | None
    email_status: str | None
    created_at: datetime


@router.get("", response_model=Page[NotificationOut])
def list_notifications(unread: bool | None = None, event: str | None = None,
                       params: PageParams = Depends(page_params), ctx: UserContext = Depends(get_current_context)):
    stmt = select(Notification).where(Notification.user_id == ctx.id)
    if unread is not None:
        stmt = stmt.where(Notification.is_read.is_(not unread))
    if event:
        stmt = stmt.where(Notification.event.in_(event.split(",")))
    if params.search:
        like = f"%{params.search}%"
        stmt = stmt.where(Notification.title.ilike(like) | Notification.message.ilike(like))
    rows, total = paginate(ctx.db, stmt, params, {"created_at": Notification.created_at},
                           Notification.id.desc())
    return page_response(rows, total, params)


@router.get("/unread-count")
def unread_count(ctx: UserContext = Depends(get_current_context)):
    n = ctx.db.scalar(select(func.count(Notification.id)).where(Notification.user_id == ctx.id,
                                                                Notification.is_read.is_(False))) or 0
    return {"count": n}


@router.put("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, ctx: UserContext = Depends(get_current_context)):
    n = ctx.db.get(Notification, notification_id)
    if n is None or n.user_id != ctx.id:
        raise NotFound("Notification not found.")
    if not n.is_read:
        n.is_read = True
        n.read_at = utcnow()
        ctx.db.commit()
    return n


@router.put("/read-all", response_model=Message)
def mark_all_read(ctx: UserContext = Depends(get_current_context)):
    res = ctx.db.execute(update(Notification).where(Notification.user_id == ctx.id, Notification.is_read.is_(False))
                         .values(is_read=True, read_at=utcnow()))
    ctx.db.commit()
    return Message(message=f"{res.rowcount} notification(s) marked as read.")
