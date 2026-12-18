"""UTC storage / application-timezone business dates."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def app_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().app_timezone)


def today() -> date:
    """Business 'today' in the configured application timezone."""
    return datetime.now(UTC).astimezone(app_tz()).date()


def days_until(d: date | None, ref: date | None = None) -> int | None:
    if d is None:
        return None
    return (d - (ref or today())).days


def validity(expiry: date | None, warn_days: int, start: date | None = None) -> str:
    from app.models.enums import Validity

    t = today()
    if start and start > t:
        return Validity.NOT_STARTED
    if expiry is None:
        return Validity.VALID
    left = (expiry - t).days
    if left < 0:
        return Validity.EXPIRED
    if left <= warn_days:
        return Validity.EXPIRING
    return Validity.VALID
