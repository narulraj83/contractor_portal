from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class WorkOrderIn(BaseModel):
    work_order_number: str = Field(min_length=2, max_length=50)
    client_id: int
    legal_entity_id: int
    unit_id: int
    contractor_id: int | None = None
    department: str | None = Field(default=None, max_length=100)
    work_description: str = Field(min_length=3, max_length=4000)
    work_order_type: str | None = Field(default=None, max_length=50)
    start_date: date
    end_date: date
    contract_value: Decimal | None = Field(default=None, ge=0, max_digits=15, decimal_places=2)
    approved_manpower: int = Field(ge=1, le=100000)
    remarks: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self


class AssignIn(BaseModel):
    contractor_id: int


class AcknowledgeIn(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)


class ExtendIn(BaseModel):
    new_end_date: date
    new_approved_manpower: int | None = Field(default=None, ge=1, le=100000)
    reason: str = Field(min_length=3, max_length=2000)


class AssignmentOut(ORMModel):
    id: int
    contractor_id: int
    assigned_at: datetime
    assigned_by: int | None
    acknowledged_at: datetime | None
    acknowledged_by: int | None
    acknowledgement_remarks: str | None
    is_current: bool


class ExtensionOut(ORMModel):
    id: int
    previous_end_date: date
    new_end_date: date
    previous_manpower: int
    new_manpower: int
    reason: str | None
    extended_by: int | None
    extended_at: datetime


class WorkOrderOut(ORMModel):
    id: int
    work_order_number: str
    client_id: int
    client_name: str | None
    legal_entity_id: int
    legal_entity_name: str | None
    unit_id: int
    unit_name: str | None
    contractor_id: int | None
    contractor_name: str | None
    department: str | None
    work_description: str
    work_order_type: str | None
    start_date: date
    end_date: date
    original_end_date: date
    contract_value: Decimal | None
    approved_manpower: int
    status: str
    remarks: str | None
    created_at: datetime
    deployed_count: int = 0
    available_positions: int = 0
    validity: str | None = None
    days_to_expiry: int | None = None
    extension_count: int = 0
    acknowledged_at: datetime | None = None


class WorkOrderDetail(WorkOrderOut):
    assignments: list[AssignmentOut]
    extensions: list[ExtensionOut]
