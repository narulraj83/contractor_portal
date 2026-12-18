from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel
from app.utils import validators as v


class ContactIn(BaseModel):
    contact_person: str = Field(min_length=2, max_length=150)
    designation: str | None = Field(default=None, max_length=100)
    mobile: str
    email: EmailStr
    alternate_mobile: str | None = None

    @field_validator("mobile", "alternate_mobile")
    @classmethod
    def _mob(cls, x):
        return v.mobile(x)


class ContactOut(ORMModel):
    id: int
    contact_person: str
    designation: str | None
    mobile: str
    email: str
    alternate_mobile: str | None
    is_primary: bool


class MappingIn(BaseModel):
    client_id: int
    legal_entity_id: int
    unit_id: int
    contractor_category: str | None = Field(default=None, max_length=50)
    service_type: str | None = Field(default=None, max_length=50)


class MappingOut(ORMModel):
    id: int
    client_id: int
    client_name: str | None
    legal_entity_id: int
    legal_entity_name: str | None
    unit_id: int
    unit_name: str | None
    contractor_category: str | None
    service_type: str | None
    is_active: bool


class ContractorIn(BaseModel):
    """Draft save: everything optional except the name. Completeness is enforced on submit."""

    name: str = Field(min_length=3, max_length=200)
    company_type: str | None = Field(default=None, max_length=50)
    registration_number: str | None = Field(default=None, max_length=50)
    pan: str | None = None
    gstin: str | None = None
    registered_address: str | None = Field(default=None, max_length=500)
    communication_address: str | None = Field(default=None, max_length=500)
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    pin_code: str | None = None
    bank_name: str | None = Field(default=None, max_length=150)
    bank_branch: str | None = Field(default=None, max_length=150)
    account_holder: str | None = Field(default=None, max_length=150)
    account_number: str | None = Field(default=None, description="Send null to keep the stored value")
    ifsc_code: str | None = None
    contact: ContactIn | None = None
    mappings: list[MappingIn] = []

    _pan = field_validator("pan")(classmethod(lambda cls, x: v.pan(x)))
    _gstin = field_validator("gstin")(classmethod(lambda cls, x: v.gstin(x)))
    _ifsc = field_validator("ifsc_code")(classmethod(lambda cls, x: v.ifsc(x)))
    _pin = field_validator("pin_code")(classmethod(lambda cls, x: v.pin_code(x)))
    _acc = field_validator("account_number")(classmethod(lambda cls, x: v.account_number(x)))

    @field_validator("registration_number")
    @classmethod
    def _reg(cls, x):
        return v.upper(x)


class ContractorListItem(ORMModel):
    id: int
    reference_no: str
    external_code: str | None
    name: str
    company_type: str | None
    pan: str | None
    gstin: str | None
    state: str | None
    status: str
    submitted_at: datetime | None
    approved_at: datetime | None
    created_at: datetime
    contact_person: str | None = None
    contact_mobile: str | None = None
    contact_email: str | None = None
    units: list[str] = []


class ContractorOut(ORMModel):
    id: int
    reference_no: str
    external_code: str | None
    status: str
    name: str
    company_type: str | None
    registration_number: str | None
    pan: str | None
    gstin: str | None
    registered_address: str | None
    communication_address: str | None
    state: str | None
    district: str | None
    pin_code: str | None
    bank_name: str | None
    bank_branch: str | None
    account_holder: str | None
    account_number: str | None
    ifsc_code: str | None
    submitted_at: datetime | None
    approved_at: datetime | None
    last_remarks: str | None
    created_at: datetime
    updated_at: datetime
    contacts: list[ContactOut]
    mappings: list[MappingOut]
    editable: bool = False


class ApprovalOut(ORMModel):
    id: int
    action: str
    from_status: str | None
    to_status: str
    remarks: str | None
    acted_by: int | None
    acted_by_name: str | None = None
    acted_at: datetime


class CompletenessItem(BaseModel):
    key: str
    label: str
    ok: bool
    section: str


class Completeness(BaseModel):
    complete: bool
    items: list[CompletenessItem]
