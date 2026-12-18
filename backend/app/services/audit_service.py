"""Audit trail: who did what to which record, with field-level changes."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models import AuditLog

if TYPE_CHECKING:
    from app.core.deps import UserContext

SENSITIVE_FIELDS = {"account_number", "uan", "esi_number", "id_proof_number", "password_hash"}


def _jsonable(v: Any) -> Any:
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    return v


def snapshot(obj: Any, fields: list[str] | None = None) -> dict:
    mapper = sa_inspect(obj).mapper
    cols = fields or [c.key for c in mapper.column_attrs]
    out = {}
    for c in cols:
        if c in ("created_at", "updated_at", "created_by", "updated_by"):
            continue
        out[c] = "***" if c in SENSITIVE_FIELDS else _jsonable(getattr(obj, c, None))
    return out


def diff(before: dict, after: dict) -> dict:
    return {
        k: {"old": before.get(k), "new": v}
        for k, v in after.items()
        if before.get(k) != v and not (k in SENSITIVE_FIELDS and before.get(k) == v)
    }


def log(
    db: Session,
    ctx: UserContext | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    summary: str | None = None,
    changes: dict | None = None,
    contractor_id: int | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=ctx.id if ctx else None,
        username=ctx.user.username if ctx else "system",
        contractor_id=contractor_id if contractor_id is not None else (ctx.contractor_id if ctx else None),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=(summary or "")[:500] or None,
        changes=changes or None,
        ip_address=ctx.ip if ctx else None,
        created_at=utcnow(),
    )
    db.add(entry)
    return entry
