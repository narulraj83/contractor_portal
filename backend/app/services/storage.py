"""File storage abstraction. LocalStorage keeps files outside any web-served directory,
under random names, and refuses keys that escape the base folder. Replace with an
object-storage implementation by providing the same three methods."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings
from app.core.exceptions import NotFound


class Storage(Protocol):
    def save(self, content: bytes, ext: str, prefix: str = "docs") -> str: ...
    def path(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, base: Path):
        self.base = base.resolve()

    def save(self, content: bytes, ext: str, prefix: str = "docs") -> str:
        now = datetime.now(UTC)
        key = f"{prefix}/{now:%Y}/{now:%m}/{uuid.uuid4().hex}.{ext}"
        target = self.path(key, must_exist=False)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key

    def path(self, key: str, must_exist: bool = True) -> Path:
        target = (self.base / key).resolve()
        if not target.is_relative_to(self.base):
            raise NotFound("File not found.")
        if must_exist and not target.is_file():
            raise NotFound("File not found.")
        return target

    def delete(self, key: str) -> None:
        try:
            self.path(key).unlink(missing_ok=True)
        except NotFound:
            pass


def get_storage() -> Storage:
    return LocalStorage(get_settings().upload_dir)
