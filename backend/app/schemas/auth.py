from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel
from app.utils import validators as v


class LoginIn(BaseModel):
    username: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class RegisterIn(BaseModel):
    company_name: str = Field(min_length=3, max_length=200)
    full_name: str = Field(min_length=2, max_length=150)
    username: str = Field(min_length=4, max_length=80, pattern=r"^[A-Za-z0-9_.\-]+$")
    email: EmailStr
    mobile: str
    password: str = Field(min_length=10, max_length=128)

    @field_validator("mobile")
    @classmethod
    def _m(cls, x):
        return v.mobile(x)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


class RoleOut(ORMModel):
    id: int
    code: str
    name: str
    user_type: str


class ScopeIn(BaseModel):
    client_id: int
    legal_entity_id: int | None = None
    unit_id: int | None = None


class ScopeOut(ORMModel):
    id: int
    client_id: int
    legal_entity_id: int | None
    unit_id: int | None


class MeOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    mobile: str | None
    user_type: str
    contractor_id: int | None
    contractor_name: str | None
    contractor_status: str | None
    contractor_reference_no: str | None
    roles: list[RoleOut]
    permissions: list[str]
    all_units_access: bool
    last_login_at: datetime | None


class UserOut(ORMModel):
    id: int
    username: str
    email: str
    full_name: str
    mobile: str | None
    user_type: str
    contractor_id: int | None
    is_active: bool
    all_units_access: bool
    last_login_at: datetime | None
    locked_until: datetime | None
    roles: list[RoleOut]
    scopes: list[ScopeOut]
    created_at: datetime


class UserCreate(BaseModel):
    username: str = Field(min_length=4, max_length=80, pattern=r"^[A-Za-z0-9_.\-]+$")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    mobile: str | None = None
    password: str = Field(min_length=10, max_length=128)
    role_codes: list[str] = Field(min_length=1)
    contractor_id: int | None = None
    all_units_access: bool = False
    scopes: list[ScopeIn] = []

    @field_validator("mobile")
    @classmethod
    def _m(cls, x):
        return v.mobile(x)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    mobile: str | None = None
    role_codes: list[str] | None = None
    is_active: bool | None = None
    all_units_access: bool | None = None
    scopes: list[ScopeIn] | None = None
    reset_password: str | None = Field(default=None, min_length=10, max_length=128)
    unlock: bool | None = None

    @field_validator("mobile")
    @classmethod
    def _m(cls, x):
        return v.mobile(x)


class LoginHistoryOut(ORMModel):
    id: int
    user_id: int | None
    username: str
    event: str
    success: bool
    reason: str | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
