"""Organisation masters and lookups. Readable by any signed-in user (needed for forms);
maintained by users with master:manage."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import UserContext, get_current_context, require
from app.core.exceptions import Conflict, NotFound
from app.models import Client, LegalEntity, LookupValue, Unit
from app.schemas.masters import (
    ClientIn,
    ClientOut,
    ClientTree,
    LegalEntityIn,
    LegalEntityOut,
    LookupIn,
    LookupOut,
    UnitIn,
    UnitOut,
)
from app.services import audit_service, lookup_service

router = APIRouter(prefix="/masters", tags=["Masters"])


@router.get("/org-tree", response_model=list[ClientTree])
def org_tree(include_inactive: bool = False, ctx: UserContext = Depends(get_current_context)):
    stmt = (
        select(Client)
        .options(selectinload(Client.legal_entities).selectinload(LegalEntity.units))
        .order_by(Client.name)
    )
    if not include_inactive:
        stmt = stmt.where(Client.is_active.is_(True))
    clients = list(ctx.db.scalars(stmt))
    allowed = ctx.allowed_unit_ids
    out = []
    for c in clients:
        les = []
        for le in sorted(c.legal_entities, key=lambda x: x.name):
            if not include_inactive and not le.is_active:
                continue
            units = [
                u for u in sorted(le.units, key=lambda x: x.name)
                if (include_inactive or u.is_active) and (allowed is None or u.id in allowed)
            ]
            if units or allowed is None:
                les.append({**LegalEntityOut.model_validate(le).model_dump(), "units": units})
        if les:
            out.append({**ClientOut.model_validate(c).model_dump(), "legal_entities": les})
    return out


def _upsert(ctx: UserContext, model, obj_id: int | None, data, entity: str):
    db = ctx.db
    if obj_id is None:
        obj = model(**data.model_dump(), created_by=ctx.id)
        db.add(obj)
        action = "CREATED"
    else:
        obj = db.get(model, obj_id)
        if obj is None:
            raise NotFound(f"{entity} not found.")
        before = audit_service.snapshot(obj)
        for k, v in data.model_dump().items():
            setattr(obj, k, v)
        obj.updated_by = ctx.id
        action = "UPDATED"
    try:
        db.flush()
    except Exception as exc:
        db.rollback()
        raise Conflict(f"A {entity.lower()} with this code already exists.") from exc
    audit_service.log(db, ctx, action, entity.lower().replace(" ", "_"), obj.id, f"{entity} {obj.name}",
                      None if action == "CREATED" else audit_service.diff(before, audit_service.snapshot(obj)))
    db.commit()
    return obj


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(data: ClientIn, ctx: UserContext = Depends(require("master:manage"))):
    return _upsert(ctx, Client, None, data, "Client")


@router.put("/clients/{obj_id}", response_model=ClientOut)
def update_client(obj_id: int, data: ClientIn, ctx: UserContext = Depends(require("master:manage"))):
    return _upsert(ctx, Client, obj_id, data, "Client")


@router.post("/legal-entities", response_model=LegalEntityOut, status_code=status.HTTP_201_CREATED)
def create_le(data: LegalEntityIn, ctx: UserContext = Depends(require("master:manage"))):
    if not ctx.db.get(Client, data.client_id):
        raise NotFound("Client not found.")
    return _upsert(ctx, LegalEntity, None, data, "Legal entity")


@router.put("/legal-entities/{obj_id}", response_model=LegalEntityOut)
def update_le(obj_id: int, data: LegalEntityIn, ctx: UserContext = Depends(require("master:manage"))):
    return _upsert(ctx, LegalEntity, obj_id, data, "Legal entity")


@router.post("/units", response_model=UnitOut, status_code=status.HTTP_201_CREATED)
def create_unit(data: UnitIn, ctx: UserContext = Depends(require("master:manage"))):
    if not ctx.db.get(LegalEntity, data.legal_entity_id):
        raise NotFound("Legal entity not found.")
    data = data.model_copy(update={"state": lookup_service.ensure_state(ctx.db, data.state)})
    return _upsert(ctx, Unit, None, data, "Unit")


@router.put("/units/{obj_id}", response_model=UnitOut)
def update_unit(obj_id: int, data: UnitIn, ctx: UserContext = Depends(require("master:manage"))):
    current = ctx.db.get(Unit, obj_id)
    data = data.model_copy(update={"state": lookup_service.ensure_state(ctx.db, data.state, current.state if current else None)})
    return _upsert(ctx, Unit, obj_id, data, "Unit")


@router.get("/lookups", response_model=list[LookupOut])
def lookups(category: str | None = None, include_inactive: bool = False,
            ctx: UserContext = Depends(get_current_context)):
    stmt = select(LookupValue).order_by(LookupValue.category, LookupValue.sort_order, LookupValue.label)
    if category:
        stmt = stmt.where(LookupValue.category.in_(category.split(",")))
    if not include_inactive:
        stmt = stmt.where(LookupValue.is_active.is_(True))
    return list(ctx.db.scalars(stmt))


@router.post("/lookups", response_model=LookupOut, status_code=status.HTTP_201_CREATED)
def create_lookup(data: LookupIn, ctx: UserContext = Depends(require("master:manage"))):
    obj = LookupValue(**data.model_dump(), created_by=ctx.id)
    ctx.db.add(obj)
    try:
        ctx.db.flush()
    except Exception as exc:
        ctx.db.rollback()
        raise Conflict("This code already exists in the category.") from exc
    audit_service.log(ctx.db, ctx, "CREATED", "lookup", obj.id, f"{obj.category}/{obj.code}")
    ctx.db.commit()
    return obj


@router.put("/lookups/{obj_id}", response_model=LookupOut)
def update_lookup(obj_id: int, data: LookupIn, ctx: UserContext = Depends(require("master:manage"))):
    obj = ctx.db.get(LookupValue, obj_id)
    if obj is None:
        raise NotFound("Lookup not found.")
    for k, v in data.model_dump(exclude={"category", "code"}).items():
        setattr(obj, k, v)
    obj.updated_by = ctx.id
    audit_service.log(ctx.db, ctx, "UPDATED", "lookup", obj.id, f"{obj.category}/{obj.code}")
    ctx.db.commit()
    return obj
