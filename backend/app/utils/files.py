"""Upload validation: extension whitelist, size limit and magic-byte content sniffing."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePath

from app.core.exceptions import ValidationFailed

ALLOWED: dict[str, str] = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._\- ]+")


def safe_filename(name: str | None) -> str:
    base = PurePath((name or "file").replace("\\", "/")).name
    base = _SAFE_NAME.sub("_", base).strip(" .") or "file"
    return base[:200]


def extension_of(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def sniff(content: bytes) -> str | None:
    """Return the detected extension family from the file's leading bytes."""
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "xls"
    if content.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                names = set(z.namelist())
            if "[Content_Types].xml" in names and any(n.startswith("xl/") for n in names):
                return "xlsx"
        except zipfile.BadZipFile:
            return None
    return None


def validate_upload(
    filename: str | None,
    content: bytes,
    max_mb: int,
    allowed_exts: list[str] | None = None,
) -> tuple[str, str, str]:
    """Validate and return (safe_name, extension, content_type)."""
    name = safe_filename(filename)
    ext = extension_of(name)
    allowed = [e.lower() for e in (allowed_exts or list(ALLOWED))]
    if ext not in ALLOWED or ext not in allowed:
        raise ValidationFailed(
            f"File type '.{ext}' is not allowed. Allowed: {', '.join(sorted(set(allowed)))}.",
            details=[{"field": "file", "message": "Unsupported file type"}],
        )
    if not content:
        raise ValidationFailed("The uploaded file is empty.", details=[{"field": "file", "message": "Empty file"}])
    if len(content) > max_mb * 1024 * 1024:
        raise ValidationFailed(
            f"File exceeds the maximum size of {max_mb} MB.",
            details=[{"field": "file", "message": "File too large"}],
        )
    detected = sniff(content)
    family = {"jpeg": "jpg"}.get(ext, ext)
    if detected != family:
        raise ValidationFailed(
            "File content does not match its extension.",
            details=[{"field": "file", "message": "Content type mismatch"}],
        )
    return name, ext, ALLOWED[ext]
