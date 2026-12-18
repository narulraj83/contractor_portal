"""Runtime-configurable settings (alert intervals, validation switches) stored in system_settings."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound, ValidationFailed
from app.models import SystemSetting

# key -> (default, category, description, validator kind)
DEFAULTS: dict[str, tuple[Any, str, str, str]] = {
    "alerts.licence_expiry_days": (
        [90, 60, 30, 15, 7, 0], "notifications",
        "Days before licence expiry at which alerts are sent (0 = on expiry date)", "int_list",
    ),
    "alerts.work_order_expiry_days": (
        [30, 15, 7, 0], "notifications", "Days before work order end date at which alerts are sent",
        "int_list",
    ),
    "alerts.document_expiry_days": (
        [30, 15, 7, 0], "notifications", "Days before document expiry at which alerts are sent",
        "int_list",
    ),
    "validity.expiring_window_days": (
        30, "validation", "Records expiring within this many days are flagged EXPIRING", "int",
    ),
    "notifications.email_enabled": (True, "notifications", "Send email copies of notifications", "bool"),
    "notifications.email_events": (
        ["*"], "notifications", "Events that also send email ('*' = all events)", "str_list",
    ),
    "contractor.duplicate_check_fields": (
        ["pan", "gstin", "registration_number"], "validation",
        "Contractor fields that must be unique across registrations", "str_list",
    ),
    "employee.min_age_years": (18, "validation", "Minimum employee age on joining date", "int"),
    "employee.max_future_joining_days": (
        30, "validation", "How far in the future a joining date may be", "int",
    ),
    "employee.block_deployment_without_documents": (
        False, "validation", "Block deployment until mandatory employee documents are uploaded", "bool",
    ),
    "licence.enforce_manpower": (
        True, "validation", "Block deployment beyond licence approved manpower at the unit", "bool",
    ),
}

ALLOWED_DUPLICATE_FIELDS = {"pan", "gstin", "registration_number"}


def get_setting(db: Session, key: str) -> Any:
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if row is not None:
        return row.value
    if key in DEFAULTS:
        return DEFAULTS[key][0]
    raise NotFound(f"Unknown setting '{key}'.")


def list_settings(db: Session) -> list[dict]:
    rows = {r.key: r for r in db.scalars(select(SystemSetting))}
    out = []
    for key, (default, category, desc, kind) in DEFAULTS.items():
        row = rows.get(key)
        out.append(
            {
                "key": key,
                "value": row.value if row else default,
                "default": default,
                "category": category,
                "description": desc,
                "kind": kind,
                "updated_at": row.updated_at if row else None,
            }
        )
    return out


def _validate(key: str, value: Any) -> Any:
    kind = DEFAULTS[key][3]
    err = ValidationFailed(f"Invalid value for {key}.", details=[{"field": key, "message": "Invalid value"}])
    if kind == "int":
        if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > 3650:
            raise err
    elif kind == "bool":
        if not isinstance(value, bool):
            raise err
    elif kind == "int_list":
        if not isinstance(value, list) or not value or not all(
            isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 365 for v in value
        ):
            raise err
        value = sorted(set(value), reverse=True)
    elif kind == "str_list":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise err
        if key == "contractor.duplicate_check_fields" and not set(value) <= ALLOWED_DUPLICATE_FIELDS:
            raise err
    return value


def update_setting(db: Session, key: str, value: Any, user_id: int) -> Any:
    if key not in DEFAULTS:
        raise NotFound(f"Unknown setting '{key}'.")
    value = _validate(key, value)
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if row is None:
        default, category, desc, kind = DEFAULTS[key]
        row = SystemSetting(key=key, category=category, description=desc, value_type=kind)
        db.add(row)
    row.value = value
    row.updated_by = user_id
    return value
