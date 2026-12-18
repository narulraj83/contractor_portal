from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class LicenceIn(BaseModel):
    client_id: int
    legal_entity_id: int
    unit_id: int
    licence_number: str = Field(min_length=2, max_length=60)
    licence_type: str = Field(min_length=2, max_length=50)
    issuing_authority: str | None = Field(default=None, max_length=200)
    issue_date: date
    expiry_date: date
    approved_manpower: int = Field(ge=0, le=100000)
    work_location: str | None = Field(default=None, max_length=300)
    remarks: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _dates(self):
        if self.expiry_date <= self.issue_date:
            raise ValueError("Expiry date must be after the issue date")
        return self


class LicenceOut(ORMModel):
    id: int
    contractor_id: int
    contractor_name: str | None
    contractor_reference_no: str | None
    client_id: int
    client_name: str | None
    legal_entity_id: int
    legal_entity_name: str | None
    unit_id: int
    unit_name: str | None
    licence_number: str
    licence_type: str
    licence_type_label: str | None = None
    is_mandatory_type: bool = False
    issuing_authority: str | None
    issue_date: date
    expiry_date: date
    approved_manpower: int
    work_location: str | None
    remarks: str | None
    approval_status: str
    review_remarks: str | None
    submitted_at: datetime | None
    approved_at: datetime | None
    renewal_count: int
    created_at: datetime
    validity: str | None = None
    days_to_expiry: int | None = None
    deployed_count: int | None = None
    open_renewal_id: int | None = None
    open_renewal_status: str | None = None


class RenewalIn(BaseModel):
    new_licence_number: str = Field(min_length=2, max_length=60)
    new_issue_date: date
    new_expiry_date: date
    new_approved_manpower: int = Field(ge=0, le=100000)
    issuing_authority: str | None = Field(default=None, max_length=200)
    work_location: str | None = Field(default=None, max_length=300)
    application_remarks: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _dates(self):
        if self.new_expiry_date <= self.new_issue_date:
            raise ValueError("New expiry date must be after the new issue date")
        return self


class RenewalOut(ORMModel):
    id: int
    licence_id: int
    contractor_id: int
    contractor_name: str | None
    status: str
    previous_licence_number: str
    previous_issue_date: date
    previous_expiry_date: date
    previous_approved_manpower: int
    new_licence_number: str
    new_issue_date: date
    new_expiry_date: date
    new_approved_manpower: int
    issuing_authority: str | None
    work_location: str | None
    application_remarks: str | None
    review_remarks: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    licence_number: str | None = None
    licence_type: str | None = None
    unit_name: str | None = None


class RenewalDecisionIn(BaseModel):
    renewal_id: int | None = None
    remarks: str | None = Field(default=None, max_length=2000)
