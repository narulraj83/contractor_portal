"""Indian statutory identifier formats and common field validators."""

from __future__ import annotations

import re

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
PIN_RE = re.compile(r"^[1-9][0-9]{5}$")
MOBILE_RE = re.compile(r"^[6-9][0-9]{9}$")
UAN_RE = re.compile(r"^[0-9]{12}$")
ESI_RE = re.compile(r"^[0-9]{10,17}$")
ACCOUNT_RE = re.compile(r"^[0-9]{9,18}$")
CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/_\-.]{0,49}$")


def _norm(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


def upper(v: str | None) -> str | None:
    v = _norm(v)
    return v.upper() if v else v


def check(pattern: re.Pattern, value: str | None, message: str) -> str | None:
    value = _norm(value)
    if value is None:
        return None
    if not pattern.match(value):
        raise ValueError(message)
    return value


def pan(v: str | None) -> str | None:
    return check(PAN_RE, upper(v), "PAN must be in the format AAAAA9999A")


def gstin(v: str | None) -> str | None:
    return check(GSTIN_RE, upper(v), "GSTIN must be a valid 15-character GST number")


def ifsc(v: str | None) -> str | None:
    return check(IFSC_RE, upper(v), "IFSC must be in the format AAAA0XXXXXX")


def pin_code(v: str | None) -> str | None:
    return check(PIN_RE, v, "PIN code must be 6 digits")


def mobile(v: str | None) -> str | None:
    v = _norm(v)
    if v and v.startswith("+91"):
        v = v[3:]
    return check(MOBILE_RE, v, "Mobile number must be a valid 10-digit Indian number")


def uan(v: str | None) -> str | None:
    return check(UAN_RE, v, "UAN must be 12 digits")


def esi(v: str | None) -> str | None:
    return check(ESI_RE, v, "ESI number must be 10-17 digits")


def account_number(v: str | None) -> str | None:
    return check(ACCOUNT_RE, v, "Account number must be 9-18 digits")
