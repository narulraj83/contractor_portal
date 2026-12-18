from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel
from app.utils import validators as v

GENDERS = {"MALE": "Male", "M": "Male", "FEMALE": "Female", "F": "Female", "OTHER": "Other", "O": "Other"}
ID_PROOF_TYPES = ["AADHAAR", "VOTER_ID", "PASSPORT", "DRIVING_LICENCE", "PAN", "OTHER"]


class EmployeeBase(BaseModel):
    employee_code: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9][A-Za-z0-9/_\-.]*$")
    name: str = Field(min_length=2, max_length=150)
    date_of_birth: date
    gender: str
    father_spouse_name: str | None = Field(default=None, max_length=150)
    mobile: str | None = None
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    emergency_contact_name: str | None = Field(default=None, max_length=150)
    emergency_contact_number: str | None = None
    date_of_joining: date
    department: str | None = Field(default=None, max_length=100)
    designation: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=50)
    shift: str | None = Field(default=None, max_length=30)
    uan: str | None = None
    esi_number: str | None = None
    id_proof_type: str | None = None
    id_proof_number: str | None = Field(default=None, max_length=40)

    @field_validator("gender")
    @classmethod
    def _g(cls, x: str):
        g = GENDERS.get((x or "").strip().upper())
        if not g:
            raise ValueError("Gender must be Male, Female or Other")
        return g

    @field_validator("mobile", "emergency_contact_number")
    @classmethod
    def _m(cls, x):
        return v.mobile(x)

    @field_validator("uan")
    @classmethod
    def _u(cls, x):
        return v.uan(x)

    @field_validator("esi_number")
    @classmethod
    def _e(cls, x):
        return v.esi(x)

    @field_validator("id_proof_type")
    @classmethod
    def _idt(cls, x):
        if x is None or not str(x).strip():
            return None
        x = str(x).strip().upper().replace(" ", "_")
        if x not in ID_PROOF_TYPES:
            raise ValueError(f"ID proof type must be one of {', '.join(ID_PROOF_TYPES)}")
        return x

    @field_validator("name", "employee_code")
    @classmethod
    def _strip(cls, x: str):
        return x.strip()


class EmployeeIn(EmployeeBase):
    work_order_id: int | None = None
    client_id: int | None = None
    legal_entity_id: int | None = None
    unit_id: int | None = None


class EmployeeUpdate(EmployeeBase):
    client_id: int | None = None
    legal_entity_id: int | None = None
    unit_id: int | None = None
    uan: str | None = None
    esi_number: str | None = None
    id_proof_number: str | None = Field(default=None, max_length=40)


class EmployeeOut(ORMModel):
    id: int
    contractor_id: int
    contractor_name: str | None
    employee_code: str
    external_code: str | None
    name: str
    date_of_birth: date
    gender: str
    father_spouse_name: str | None
    mobile: str | None
    email: str | None
    address: str | None
    emergency_contact_name: str | None
    emergency_contact_number: str | None
    date_of_joining: date
    client_id: int | None
    client_name: str | None
    legal_entity_id: int | None
    legal_entity_name: str | None
    unit_id: int | None
    unit_name: str | None
    department: str | None
    designation: str | None
    category: str | None
    shift: str | None
    current_work_order_id: int | None
    work_order_number: str | None
    status: str
    exit_date: date | None
    exit_reason: str | None
    uan: str | None
    esi_number: str | None
    id_proof_type: str | None
    id_proof_number: str | None
    created_at: datetime
    updated_at: datetime
    documents_complete: bool = False
    missing_documents: list[str] = []
    warnings: list[str] = []


class DeploymentOut(ORMModel):
    id: int
    work_order_id: int
    work_order_number: str | None
    unit_id: int
    from_date: date
    to_date: date | None
    is_current: bool
    end_reason: str | None
    remarks: str | None


class TransferIn(BaseModel):
    work_order_id: int
    from_date: date
    remarks: str | None = Field(default=None, max_length=1000)


class ExitIn(BaseModel):
    exit_date: date
    reason: str = Field(min_length=2, max_length=255)


class ImportCommitIn(BaseModel):
    import_id: str = Field(pattern=r"^[a-f0-9]{32}$")
