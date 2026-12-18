from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class Message(BaseModel):
    message: str
    data: Any | None = None


class RemarksIn(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)


class RequiredRemarksIn(BaseModel):
    remarks: str = Field(min_length=3, max_length=2000)


def strip_or_none(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v
