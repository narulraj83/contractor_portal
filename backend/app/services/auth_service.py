"""Login with lockout, refresh-token rotation, logout, self-registration, user management."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext, units_for_scopes
from app.core.exceptions import (
    AccountLocked,
    BusinessRuleViolation,
    Conflict,
    Forbidden,
    NotFound,
    Unauthorized,
    ValidationFailed,
)
from app.core.security import (
    check_password_policy,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    utcnow,
    verify_password,
)
from app.models import (
    Client,
    Contractor,
    ContractorContact,
    LegalEntity,
    LoginHistory,
    RefreshToken,
    Role,
    Unit,
    User,
    UserRole,
    UserScope,
)
from app.models.enums import ContractorStatus, RoleCode, UserType
from app.schemas.auth import RegisterIn, UserCreate, UserUpdate
from app.services import audit_service


def _history(db: Session, user: User | None, username: str, event: str, success: bool,
             reason: str | None, ip: str | None, ua: str | None) -> None:
    db.add(
        LoginHistory(
            user_id=user.id if user else None,
            username=username[:80],
            event=event,
            success=success,
            reason=reason,
            ip_address=ip,
            user_agent=(ua or "")[:255] or None,
            created_at=utcnow(),
        )
    )


def _issue_tokens(db: Session, user: User, ip: str | None, ua: str | None) -> tuple[str, str]:
    s = get_settings()
    raw, hashed = new_refresh_token()
    now = utcnow()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hashed,
            issued_at=now,
            expires_at=now + timedelta(days=s.refresh_token_days),
            ip_address=ip,
            user_agent=(ua or "")[:255] or None,
        )
    )
    return create_access_token(user.id), raw


def login(db: Session, username: str, password: str, ip: str | None, ua: str | None) -> tuple[str, str]:
    s = get_settings()
    ident = username.strip().lower()
    user = db.scalar(
        select(User).where(
            or_(func.lower(User.username) == ident, func.lower(User.email) == ident),
            User.is_deleted.is_(False),
        )
    )
    now = utcnow()
    generic = Unauthorized("Invalid username or password.", code="invalid_credentials")
    if user is None:
        _history(db, None, username, "LOGIN", False, "unknown_user", ip, ua)
        db.commit()
        raise generic
    if user.locked_until and user.locked_until > now:
        _history(db, user, username, "LOGIN", False, "locked", ip, ua)
        db.commit()
        mins = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        raise AccountLocked(f"Account locked after repeated failed attempts. Try again in {mins} minute(s).")
    if not verify_password(password, user.password_hash):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        reason = "bad_password"
        if user.failed_login_attempts >= s.max_failed_logins:
            user.locked_until = now + timedelta(minutes=s.lockout_minutes)
            user.failed_login_attempts = 0
            reason = "locked_after_failures"
        _history(db, user, username, "LOGIN", False, reason, ip, ua)
        db.commit()
        raise generic
    if not user.is_active:
        _history(db, user, username, "LOGIN", False, "inactive", ip, ua)
        db.commit()
        raise Unauthorized("Your account is inactive. Contact the administrator.", code="inactive")
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    access, refresh = _issue_tokens(db, user, ip, ua)
    _history(db, user, user.username, "LOGIN", True, None, ip, ua)
    db.commit()
    return access, refresh


def refresh(db: Session, raw: str | None, ip: str | None, ua: str | None) -> tuple[str, str]:
    if not raw:
        raise Unauthorized("Session expired. Please sign in again.", code="token_expired")
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    now = utcnow()
    if row is None or row.expires_at < now:
        raise Unauthorized("Session expired. Please sign in again.", code="token_expired")
    if row.revoked_at is not None:
        # Reuse of a rotated token: revoke the whole family for safety.
        for t in db.scalars(select(RefreshToken).where(RefreshToken.user_id == row.user_id,
                                                       RefreshToken.revoked_at.is_(None))):
            t.revoked_at = now
        db.commit()
        raise Unauthorized("Session expired. Please sign in again.", code="token_reused")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active or user.is_deleted:
        raise Unauthorized("Account is not active.")
    access, new_raw = _issue_tokens(db, user, ip, ua)
    db.flush()
    row.revoked_at = now
    row.replaced_by_id = db.scalar(select(RefreshToken.id).where(RefreshToken.token_hash == hash_token(new_raw)))
    db.commit()
    return access, new_raw


def logout(db: Session, raw: str | None, ctx_user: User | None, ip: str | None, ua: str | None) -> None:
    if raw:
        row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
        if row and row.revoked_at is None:
            row.revoked_at = utcnow()
            user = db.get(User, row.user_id)
            _history(db, user, user.username if user else "?", "LOGOUT", True, None, ip, ua)
    db.commit()


def change_password(db: Session, ctx: UserContext, current: str, new: str) -> None:
    if not verify_password(current, ctx.user.password_hash):
        raise ValidationFailed("Current password is incorrect.",
                               details=[{"field": "current_password", "message": "Incorrect password"}])
    check_password_policy(new)
    ctx.user.password_hash = hash_password(new)
    ctx.user.password_changed_at = utcnow()
    for t in db.scalars(select(RefreshToken).where(RefreshToken.user_id == ctx.id,
                                                   RefreshToken.revoked_at.is_(None))):
        t.revoked_at = utcnow()
    audit_service.log(db, ctx, "PASSWORD_CHANGED", "user", ctx.id, "Password changed")
    db.commit()


def _ensure_unique_user(db: Session, username: str, email: str, exclude_id: int | None = None) -> None:
    q = select(User.id).where(
        or_(func.lower(User.username) == username.lower(), func.lower(User.email) == email.lower())
    )
    if exclude_id:
        q = q.where(User.id != exclude_id)
    if db.scalar(q):
        raise Conflict("A user with this username or email already exists.",
                       details=[{"field": "username", "message": "Already registered"}])


def _roles(db: Session, codes: list[str], user_type: str) -> list[Role]:
    roles = list(db.scalars(select(Role).where(Role.code.in_(codes))))
    if len(roles) != len(set(codes)):
        raise ValidationFailed("Unknown role code supplied.", details=[{"field": "role_codes", "message": "Unknown role"}])
    if any(r.user_type != user_type for r in roles):
        raise ValidationFailed("Roles must match the user type.", details=[{"field": "role_codes", "message": "Role/user type mismatch"}])
    return roles


def new_reference_placeholder() -> str:
    return "TMP-" + uuid.uuid4().hex[:24]


def finalize_reference(c: Contractor) -> None:
    c.reference_no = f"CSP-{utcnow().year}-{c.id:05d}"


def register_contractor(db: Session, data: RegisterIn, ip: str | None) -> User:
    if not get_settings().allow_self_registration:
        raise Forbidden("Self registration is disabled. Contact the CLMS administrator.")
    check_password_policy(data.password)
    _ensure_unique_user(db, data.username, data.email)
    contractor = Contractor(
        reference_no=new_reference_placeholder(), name=data.company_name.strip(),
        status=ContractorStatus.DRAFT,
    )
    db.add(contractor)
    db.flush()
    finalize_reference(contractor)
    contractor.contacts.append(
        ContractorContact(contact_person=data.full_name, mobile=data.mobile, email=data.email, is_primary=True)
    )
    user = User(
        username=data.username, email=data.email.lower(), full_name=data.full_name, mobile=data.mobile,
        password_hash=hash_password(data.password), user_type=UserType.CONTRACTOR,
        contractor_id=contractor.id, password_changed_at=utcnow(),
    )
    user.roles = _roles(db, [RoleCode.CONTRACTOR_ADMIN], UserType.CONTRACTOR)
    db.add(user)
    db.flush()
    contractor.created_by = user.id
    ctx = UserContext(user=user, db=db, ip=ip)
    audit_service.log(db, ctx, "REGISTERED", "contractor", contractor.id,
                      f"Self registration for {contractor.name}", contractor_id=contractor.id)
    db.commit()
    return user


# ---------- user management ----------
def _validate_scopes(db: Session, scopes) -> list[UserScope]:
    out = []
    for s in scopes:
        if not db.get(Client, s.client_id):
            raise ValidationFailed("Unknown client in scope.")
        if s.legal_entity_id:
            le = db.get(LegalEntity, s.legal_entity_id)
            if not le or le.client_id != s.client_id:
                raise ValidationFailed("Legal entity does not belong to the client.")
        if s.unit_id:
            u = db.get(Unit, s.unit_id)
            if not u or (s.legal_entity_id and u.legal_entity_id != s.legal_entity_id):
                raise ValidationFailed("Unit does not belong to the legal entity.")
        out.append(UserScope(client_id=s.client_id, legal_entity_id=s.legal_entity_id, unit_id=s.unit_id))
    return out


def _check_grant(ctx: UserContext, scopes: list[UserScope], all_units: bool) -> None:
    """A scoped administrator cannot grant more data access than they hold."""
    if ctx.user.all_units_access:
        return
    if all_units:
        raise Forbidden("Only administrators with access to all units can grant it.")
    allowed = ctx.allowed_unit_ids or set()
    granted = units_for_scopes(ctx.db, scopes)
    if not granted <= allowed:
        raise Forbidden("You cannot grant access to units outside your own scope.")


def list_users_stmt(ctx: UserContext):
    stmt = select(User).where(User.is_deleted.is_(False))
    if ctx.is_contractor:
        stmt = stmt.where(User.contractor_id == ctx.contractor_id)
    return stmt


def create_user(db: Session, ctx: UserContext, data: UserCreate) -> User:
    check_password_policy(data.password)
    _ensure_unique_user(db, data.username, data.email)
    if ctx.is_contractor:
        user_type, contractor_id = UserType.CONTRACTOR, ctx.contractor_id
    else:
        user_type = UserType.CONTRACTOR if data.contractor_id else UserType.CLMS
        contractor_id = data.contractor_id
        if contractor_id:
            ctx.ensure_contractor(contractor_id)
    roles = _roles(db, data.role_codes, user_type)
    user = User(
        username=data.username, email=data.email.lower(), full_name=data.full_name, mobile=data.mobile,
        password_hash=hash_password(data.password), user_type=user_type, contractor_id=contractor_id,
        all_units_access=bool(data.all_units_access) and user_type == UserType.CLMS,
        password_changed_at=utcnow(), created_by=ctx.id,
    )
    user.roles = roles
    if user_type == UserType.CLMS:
        scopes = _validate_scopes(db, data.scopes)
        _check_grant(ctx, scopes, user.all_units_access)
        user.scopes = scopes
    db.add(user)
    db.flush()
    audit_service.log(db, ctx, "CREATED", "user", user.id,
                      f"User {user.username} created with roles {', '.join(data.role_codes)}",
                      contractor_id=contractor_id)
    db.commit()
    return user


def get_user(db: Session, ctx: UserContext, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.is_deleted:
        raise NotFound("User not found.")
    if ctx.is_contractor and user.contractor_id != ctx.contractor_id:
        raise NotFound("User not found.")
    return user


def update_user(db: Session, ctx: UserContext, user_id: int, data: UserUpdate) -> User:
    user = get_user(db, ctx, user_id)
    changes: dict = {}
    if data.email and data.email.lower() != user.email:
        _ensure_unique_user(db, user.username, data.email, exclude_id=user.id)
        changes["email"] = {"old": user.email, "new": data.email.lower()}
        user.email = data.email.lower()
    for f in ("full_name", "mobile"):
        val = getattr(data, f)
        if val is not None and val != getattr(user, f):
            changes[f] = {"old": getattr(user, f), "new": val}
            setattr(user, f, val)
    if data.is_active is not None and data.is_active != user.is_active:
        if user.id == ctx.id and not data.is_active:
            raise BusinessRuleViolation("You cannot deactivate your own account.")
        changes["is_active"] = {"old": user.is_active, "new": data.is_active}
        user.is_active = data.is_active
    if data.role_codes is not None:
        roles = _roles(db, data.role_codes, user.user_type)
        if user.id == ctx.id and set(data.role_codes) != {r.code for r in user.roles}:
            raise BusinessRuleViolation("You cannot change your own roles.")
        changes["roles"] = {"old": [r.code for r in user.roles], "new": data.role_codes}
        db.query(UserRole).filter(UserRole.user_id == user.id).delete()
        db.flush()
        user.roles = roles
    if user.user_type == UserType.CLMS and not ctx.is_contractor:
        if data.all_units_access is not None:
            _check_grant(ctx, [], data.all_units_access)
            user.all_units_access = data.all_units_access
        if data.scopes is not None:
            scopes = _validate_scopes(db, data.scopes)
            _check_grant(ctx, scopes, False)
            user.scopes = scopes
            changes["scopes"] = {"new": [s.model_dump() for s in data.scopes]}
    if data.reset_password:
        check_password_policy(data.reset_password)
        user.password_hash = hash_password(data.reset_password)
        user.password_changed_at = utcnow()
        changes["password"] = "reset"
    if data.unlock:
        user.locked_until = None
        user.failed_login_attempts = 0
        changes["unlocked"] = True
    user.updated_by = ctx.id
    audit_service.log(db, ctx, "UPDATED", "user", user.id, f"User {user.username} updated", changes,
                      contractor_id=user.contractor_id)
    db.commit()
    return user


def me_payload(db: Session, ctx: UserContext) -> dict:
    u = ctx.user
    contractor = db.get(Contractor, u.contractor_id) if u.contractor_id else None
    return {
        "id": u.id, "username": u.username, "email": u.email, "full_name": u.full_name,
        "mobile": u.mobile, "user_type": u.user_type, "contractor_id": u.contractor_id,
        "contractor_name": contractor.name if contractor else None,
        "contractor_status": contractor.status if contractor else None,
        "contractor_reference_no": contractor.reference_no if contractor else None,
        "roles": u.roles, "permissions": sorted(ctx.permissions),
        "all_units_access": u.all_units_access, "last_login_at": u.last_login_at,
    }
