from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class UnitOut(ORMModel):
    id: int
    legal_entity_id: int
    code: str
    name: str
    address: str | None
    state: str | None
    external_code: str | None
    is_active: bool


class LegalEntityOut(ORMModel):
    id: int
    client_id: int
    code: str
    name: str
    external_code: str | None
    is_active: bool


class LegalEntityTree(LegalEntityOut):
    units: list[UnitOut]


class ClientOut(ORMModel):
    id: int
    code: str
    name: str
    external_code: str | None
    is_active: bool


class ClientTree(ClientOut):
    legal_entities: list[LegalEntityTree]


class ClientIn(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=2, max_length=200)
    external_code: str | None = Field(default=None, max_length=50)
    is_active: bool = True


class LegalEntityIn(ClientIn):
    client_id: int


class UnitIn(ClientIn):
    legal_entity_id: int
    address: str | None = Field(default=None, max_length=500)
    state: str | None = Field(default=None, max_length=100)


class LookupOut(ORMModel):
    id: int
    category: str
    code: str
    label: str
    sort_order: int
    attributes: dict | None
    is_active: bool


class LookupIn(BaseModel):
    category: str = Field(min_length=2, max_length=40)
    code: str = Field(min_length=1, max_length=50)
    label: str = Field(min_length=1, max_length=150)
    sort_order: int = 0
    attributes: dict | None = None
    is_active: bool = True
