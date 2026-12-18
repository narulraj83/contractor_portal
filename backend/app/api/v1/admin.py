"""CLMS administration: settings & notification rules, document requirements, audit logs,
login history and on-demand jobs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends
from fastapi import status as http
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from app.core.deps import UserContext, require
from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.models import AuditLog, DocumentCategory, LoginHistory
from app.models.enums import DocumentEntity
from app.schemas.auth import LoginHistoryOut
from app.schemas.common import ORMModel, Page
from app.schemas.document import DocumentCategoryIn, DocumentCategoryOut
from app.services import audit_service, expiry_service, settings_service
from app.services.notification_service import Event
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/admin", tags=["Administration"])


class SettingValueIn(BaseModel):
    value: Any


class AuditLogOut(ORMModel):
    id: int
    user_id: int | None
    username: str | None
    contractor_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    summary: str | None
    changes: dict | None
    ip_address: str | None
    created_at: datetime


@router.get("/settings")
def list_settings(ctx: UserContext = Depends(require("settings:view"))):
    return {"settings": settings_service.list_settings(ctx.db), "events": Event.ALL}


@router.put("/settings/{key}")
def update_setting(key: str, data: SettingValueIn, ctx: UserContext = Depends(require("settings:manage"))):
    old = settings_service.get_setting(ctx.db, key)
    value = settings_service.update_setting(ctx.db, key, data.value, ctx.id)
    audit_service.log(ctx.db, ctx, "SETTING_UPDATED", "system_setting", None, f"{key} updated",
                      {key: {"old": old, "new": value}})
    ctx.db.commit()
    return {"key": key, "value": value}


@router.get("/document-categories", response_model=list[DocumentCategoryOut])
def list_categories(ctx: UserContext = Depends(require("settings:view"))):
    return list(ctx.db.scalars(select(DocumentCategory).order_by(DocumentCategory.entity_type,
                                                                 DocumentCategory.sort_order)))


def _check_category(data: DocumentCategoryIn) -> None:
    if data.entity_type not in {e.value for e in DocumentEntity}:
        raise ValidationFailed("Unknown entity type.", details=[{"field": "entity_type", "message": "Invalid"}])
    allowed = {"pdf", "jpg", "jpeg", "png", "xls", "xlsx"}
    if data.allowed_extensions and not set(data.allowed_extensions) <= allowed:
        raise ValidationFailed("Unsupported file extension.", details=[{"field": "allowed_extensions",
                                                                        "message": f"Allowed: {', '.join(sorted(allowed))}"}])


@router.post("/document-categories", response_model=DocumentCategoryOut, status_code=http.HTTP_201_CREATED)
def create_category(data: DocumentCategoryIn, ctx: UserContext = Depends(require("settings:manage"))):
    _check_category(data)
    if ctx.db.scalar(select(DocumentCategory.id).where(DocumentCategory.code == data.code)):
        raise Conflict("Category code already exists.")
    cat = DocumentCategory(**data.model_dump(), created_by=ctx.id)
    ctx.db.add(cat)
    ctx.db.flush()
    audit_service.log(ctx.db, ctx, "CREATED", "document_category", cat.id, f"Document category {cat.code}")
    ctx.db.commit()
    return cat


@router.put("/document-categories/{cat_id}", response_model=DocumentCategoryOut)
def update_category(cat_id: int, data: DocumentCategoryIn, ctx: UserContext = Depends(require("settings:manage"))):
    _check_category(data)
    cat = ctx.db.get(DocumentCategory, cat_id)
    if cat is None:
        raise NotFound("Category not found.")
    before = audit_service.snapshot(cat)
    for k, v in data.model_dump(exclude={"code", "entity_type"}).items():
        setattr(cat, k, v)
    cat.updated_by = ctx.id
    ctx.db.flush()
    audit_service.log(ctx.db, ctx, "UPDATED", "document_category", cat.id, f"Document category {cat.code}",
                      audit_service.diff(before, audit_service.snapshot(cat)))
    ctx.db.commit()
    return cat


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(entity_type: str | None = None, entity_id: int | None = None, action: str | None = None,
               user_id: int | None = None, contractor_id: int | None = None, date_from: date | None = None,
               date_to: date | None = None, params: PageParams = Depends(page_params),
               ctx: UserContext = Depends(require("audit:view"))):
    stmt = select(AuditLog)
    allowed = ctx.allowed_unit_ids
    if allowed is not None:
        # scoped auditors see entries for contractors in their units and their own actions
        from app.models import ContractorClientMapping
        sub = select(ContractorClientMapping.contractor_id).where(ContractorClientMapping.unit_id.in_(allowed or {-1}))
        stmt = stmt.where(or_(AuditLog.contractor_id.in_(sub), AuditLog.user_id == ctx.id))
    for col, val in ((AuditLog.entity_type, entity_type), (AuditLog.entity_id, entity_id),
                     (AuditLog.action, action), (AuditLog.user_id, user_id), (AuditLog.contractor_id, contractor_id)):
        if val:
            stmt = stmt.where(col == val)
    if date_from:
        stmt = stmt.where(func.date(AuditLog.created_at) >= date_from)
    if date_to:
        stmt = stmt.where(func.date(AuditLog.created_at) <= date_to)
    if params.search:
        like = f"%{params.search}%"
        stmt = stmt.where(or_(AuditLog.summary.ilike(like), AuditLog.username.ilike(like)))
    rows, total = paginate(ctx.db, stmt, params, {"created_at": AuditLog.created_at, "action": AuditLog.action},
                           AuditLog.id.desc())
    return page_response(rows, total, params)


@router.get("/login-history", response_model=Page[LoginHistoryOut])
def login_history(user_id: int | None = None, success: bool | None = None, params: PageParams = Depends(page_params),
                  ctx: UserContext = Depends(require("audit:view"))):
    stmt = select(LoginHistory)
    if user_id:
        stmt = stmt.where(LoginHistory.user_id == user_id)
    if success is not None:
        stmt = stmt.where(LoginHistory.success.is_(success))
    if params.search:
        stmt = stmt.where(LoginHistory.username.ilike(f"%{params.search}%"))
    rows, total = paginate(ctx.db, stmt, params, {"created_at": LoginHistory.created_at}, LoginHistory.id.desc())
    return page_response(rows, total, params)


@router.post("/jobs/run-expiry-check")
def run_expiry_check(ctx: UserContext = Depends(require("settings:manage"))):
    result = expiry_service.run_all(ctx.db)
    audit_service.log(ctx.db, ctx, "JOB_RUN", "system", None, f"Expiry check run manually: {result}")
    ctx.db.commit()
    return result
