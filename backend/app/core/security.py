"""Password hashing (argon2), JWT tokens and PII field encryption (Fernet)."""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings
from app.core.exceptions import Unauthorized, ValidationFailed

_hasher = PasswordHasher()
_PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{10,128}$")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def check_password_policy(password: str) -> None:
    if not _PASSWORD_RE.match(password or ""):
        raise ValidationFailed(
            "Password must be 10-128 characters and contain at least one letter and one digit.",
            details=[{"field": "password", "message": "Weak password"}],
        )


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def create_access_token(user_id: int, extra: dict[str, Any] | None = None) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=s.access_token_minutes),
        "jti": uuid.uuid4().hex,
        **(extra or {}),
    }
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    s = get_settings()
    try:
        payload = jwt.decode(token, s.secret_key, algorithms=[s.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise Unauthorized("Session expired. Please sign in again.", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid authentication token.") from exc
    if payload.get("type") != "access":
        raise Unauthorized("Invalid authentication token.")
    return payload


def new_refresh_token() -> tuple[str, str]:
    """Return (raw token for the client, sha256 hash for storage)."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------- PII encryption ----------
@lru_cache
def _fernet() -> MultiFernet | None:
    keys = [k.strip() for k in get_settings().pii_encryption_keys.split(",") if k.strip()]
    if not keys:
        return None
    return MultiFernet([Fernet(k.encode()) for k in keys])


def encrypt_value(value: str | None) -> str | None:
    if value is None or value == "":
        return value
    f = _fernet()
    if f is None:
        if get_settings().is_production:
            raise RuntimeError("PII_ENCRYPTION_KEYS must be configured in production.")
        return "plain:" + value
    return "enc:" + f.encrypt(value.encode()).decode()


def decrypt_value(value: str | None) -> str | None:
    if not value:
        return value
    if value.startswith("plain:"):
        return value[6:]
    if value.startswith("enc:"):
        f = _fernet()
        if f is None:
            return None
        try:
            return f.decrypt(value[4:].encode()).decode()
        except InvalidToken:
            return None
    return value


def mask_value(value: str | None, visible: int = 4) -> str | None:
    if not value:
        return value
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]
