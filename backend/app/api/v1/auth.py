from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext, get_current_context
from app.db.session import get_db
from app.schemas.auth import ChangePasswordIn, LoginIn, MeOut, RegisterIn, TokenOut
from app.schemas.common import Message
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _set_refresh_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.refresh_cookie_name, raw, max_age=s.refresh_token_days * 86400, httponly=True,
        secure=s.cookie_secure, samesite="strict", path=f"{s.api_prefix}/auth",
    )


def _token(access: str) -> TokenOut:
    return TokenOut(access_token=access, expires_in=get_settings().access_token_minutes * 60)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    access, refresh = auth_service.login(
        db, data.username, data.password, _ip(request), request.headers.get("user-agent")
    )
    _set_refresh_cookie(response, refresh)
    return _token(access)


@router.post("/refresh", response_model=TokenOut)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    access, new_raw = auth_service.refresh(db, raw, _ip(request), request.headers.get("user-agent"))
    _set_refresh_cookie(response, new_raw)
    return _token(access)


@router.post("/logout", response_model=Message)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    auth_service.logout(db, request.cookies.get(s.refresh_cookie_name), None, _ip(request),
                        request.headers.get("user-agent"))
    response.delete_cookie(s.refresh_cookie_name, path=f"{s.api_prefix}/auth")
    return Message(message="Signed out.")


@router.get("/me", response_model=MeOut)
def me(ctx: UserContext = Depends(get_current_context)):
    return auth_service.me_payload(ctx.db, ctx)


@router.post("/register", response_model=Message, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    user = auth_service.register_contractor(db, data, _ip(request))
    return Message(message="Registration account created. Sign in to complete your company registration.",
                   data={"user_id": user.id, "contractor_id": user.contractor_id})


@router.post("/change-password", response_model=Message)
def change_password(data: ChangePasswordIn, ctx: UserContext = Depends(get_current_context)):
    auth_service.change_password(ctx.db, ctx, data.current_password, data.new_password)
    return Message(message="Password changed. Other sessions have been signed out.")
