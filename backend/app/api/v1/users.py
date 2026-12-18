from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import or_, select

from app.core.deps import UserContext, require
from app.models import Role, User
from app.models.enums import UserType
from app.schemas.auth import RoleOut, UserCreate, UserOut, UserUpdate
from app.schemas.common import Page
from app.services import auth_service
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=Page[UserOut])
def list_users(
    user_type: str | None = None,
    contractor_id: int | None = None,
    params: PageParams = Depends(page_params),
    ctx: UserContext = Depends(require("user:manage")),
):
    stmt = auth_service.list_users_stmt(ctx)
    if user_type:
        stmt = stmt.where(User.user_type == user_type)
    if contractor_id and not ctx.is_contractor:
        stmt = stmt.where(User.contractor_id == contractor_id)
    if params.search:
        like = f"%{params.search}%"
        stmt = stmt.where(or_(User.username.ilike(like), User.full_name.ilike(like), User.email.ilike(like)))
    rows, total = paginate(ctx.db, stmt, params,
                           {"username": User.username, "full_name": User.full_name,
                            "created_at": User.created_at, "last_login_at": User.last_login_at},
                           User.id.desc())
    return page_response(rows, total, params)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(ctx: UserContext = Depends(require("user:manage"))):
    stmt = select(Role).order_by(Role.id)
    if ctx.is_contractor:
        stmt = stmt.where(Role.user_type == UserType.CONTRACTOR)
    return list(ctx.db.scalars(stmt))


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, ctx: UserContext = Depends(require("user:manage"))):
    return auth_service.create_user(ctx.db, ctx, data)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int, ctx: UserContext = Depends(require("user:manage"))):
    return auth_service.get_user(ctx.db, ctx, user_id)


@router.put("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, ctx: UserContext = Depends(require("user:manage"))):
    return auth_service.update_user(ctx.db, ctx, user_id, data)
