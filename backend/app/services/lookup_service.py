"""Validation of values that must come from a master reference list."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailed
from app.models import LookupValue
from app.models.enums import LookupCategory


def ensure_state(db: Session, value: str | None, current: str | None = None, field: str = "state") -> str | None:
    """Return the canonical STATE master label for ``value``.

    States are stored by label. Blank stays blank; an unchanged value is kept even if
    that state has since been deactivated, so old records can still be edited.
    """
    value = (value or "").strip() or None
    if value is None or value == current:
        return value
    labels = db.scalars(select(LookupValue.label).where(
        LookupValue.category == LookupCategory.STATE, LookupValue.is_active.is_(True)))
    match = {lbl.casefold(): lbl for lbl in labels}.get(value.casefold())
    if match is None:
        raise ValidationFailed("Select a state from the State master list.",
                               details=[{"field": field, "message": "Select a state from the list"}])
    return match
