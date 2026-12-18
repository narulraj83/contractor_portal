"""Request dependencies: authenticated user context, permission checks and data scope."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden, NotFound, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import ContractorClientMapping, LegalEntity, Unit, User
from app.models.enums import UserType

_bearer = HTTPBearer(auto_error=False)


def units_for_scopes(db: Session, scopes) -> set[int]:
    """Resolve client / legal-entity / unit scope rows to the concrete unit ids they cover."""
    units: set[int] = set()
    for s in scopes:
        if s.unit_id:
            units.add(s.unit_id)
        elif s.legal_entity_id:
            units |= set(db.scalars(select(Unit.id).where(Unit.legal_entity_id == s.legal_entity_id)))
        else:
            units |= set(
                db.scalars(
                    select(Unit.id)
                    .join(LegalEntity, LegalEntity.id == Unit.legal_entity_id)
                    .where(LegalEntity.client_id == s.client_id)
                )
            )
    return units


@dataclass
class UserContext:
    """Everything a service needs to authorise and audit an operation."""

    user: User
    db: Session
    ip: str | None = None
    permissions: frozenset[str] = field(default_factory=frozenset)

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def is_contractor(self) -> bool:
        return self.user.user_type == UserType.CONTRACTOR

    @property
    def contractor_id(self) -> int | None:
        return self.user.contractor_id if self.is_contractor else None

    @property
    def role_codes(self) -> list[str]:
        return [r.code for r in self.user.roles]

    def has(self, perm: str) -> bool:
        return perm in self.permissions

    def require(self, perm: str) -> None:
        if perm not in self.permissions:
            raise Forbidden(f"You do not have permission to perform this action ({perm}).")

    @cached_property
    def allowed_unit_ids(self) -> set[int] | None:
        """None means unrestricted. Contractor users are scoped by contractor, not units."""
        if self.is_contractor or self.user.all_units_access:
            return None
        return units_for_scopes(self.db, self.user.scopes)

    # ---- scope helpers ----
    def scope_contractor_column(self, stmt, contractor_col, unit_col=None):
        """Restrict a select() to the records this user may see."""
        if self.is_contractor:
            return stmt.where(contractor_col == (self.contractor_id or -1))
        allowed = self.allowed_unit_ids
        if allowed is None:
            return stmt
        if unit_col is not None:
            return stmt.where(unit_col.in_(allowed or {-1}))
        sub = select(ContractorClientMapping.contractor_id).where(
            ContractorClientMapping.unit_id.in_(allowed or {-1})
        )
        return stmt.where(contractor_col.in_(sub))

    def ensure_contractor(self, contractor_id: int | None) -> None:
        if contractor_id is None:
            raise NotFound("Record not found.")
        if self.is_contractor:
            if contractor_id != self.contractor_id:
                raise NotFound("Record not found.")
            return
        allowed = self.allowed_unit_ids
        if allowed is None:
            return
        hit = self.db.scalar(
            select(ContractorClientMapping.id).where(
                ContractorClientMapping.contractor_id == contractor_id,
                ContractorClientMapping.unit_id.in_(allowed or {-1}),
            )
        )
        if not hit:
            raise NotFound("Record not found.")

    def ensure_unit(self, unit_id: int | None) -> None:
        if self.is_contractor:
            return
        allowed = self.allowed_unit_ids
        if allowed is not None and unit_id not in allowed:
            raise NotFound("Record not found.")

    def ensure_record(self, contractor_id: int | None, unit_id: int | None = None) -> None:
        """Contractor users: must own the record. CLMS users: unit (or contractor) in scope."""
        if self.is_contractor or unit_id is None:
            self.ensure_contractor(contractor_id)
        else:
            self.ensure_unit(unit_id)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def get_current_context(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> UserContext:
    if creds is None or creds.scheme.lower() != "bearer":
        raise Unauthorized("Authentication required.")
    payload = decode_access_token(creds.credentials)
    user = db.get(User, int(payload["sub"]))
    if user is None or user.is_deleted or not user.is_active:
        raise Unauthorized("Account is not active.")
    perms = frozenset(p.code for r in user.roles for p in r.permissions)
    return UserContext(user=user, db=db, ip=_client_ip(request), permissions=perms)


def require(*perms: str) -> Callable[..., UserContext]:
    """Dependency: authenticated user holding ALL the given permissions."""

    def _dep(ctx: UserContext = Depends(get_current_context)) -> UserContext:
        for p in perms:
            ctx.require(p)
        return ctx

    return _dep


def require_any(*perms: str) -> Callable[..., UserContext]:
    def _dep(ctx: UserContext = Depends(get_current_context)) -> UserContext:
        if not any(ctx.has(p) for p in perms):
            raise Forbidden("You do not have permission to perform this action.")
        return ctx

    return _dep
