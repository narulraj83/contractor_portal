from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class DocumentCategoryOut(ORMModel):
    id: int
    code: str
    name: str
    entity_type: str
    group_name: str
    is_mandatory: bool
    requires_expiry: bool
    requires_number: bool
    allowed_extensions: list[str] | None
    max_size_mb: int | None
    sort_order: int
    description: str | None
    is_active: bool


class DocumentCategoryIn(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=2, max_length=150)
    entity_type: str
    group_name: str = Field(min_length=2, max_length=60)
    is_mandatory: bool = False
    requires_expiry: bool = False
    requires_number: bool = False
    allowed_extensions: list[str] | None = None
    max_size_mb: int | None = Field(default=None, ge=1, le=50)
    sort_order: int = 0
    description: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class DocumentOut(ORMModel):
    id: int
    contractor_id: int | None
    contractor_name: str | None
    category_id: int
    category_code: str
    category_name: str
    group_name: str
    entity_type: str
    entity_id: int | None
    unit_id: int | None
    title: str | None
    document_number: str | None
    issue_date: date | None
    expiry_date: date | None
    version: int
    root_document_id: int | None
    previous_version_id: int | None
    is_current: bool
    status: str
    review_remarks: str | None
    reviewed_at: datetime | None
    original_filename: str
    content_type: str
    file_size: int
    created_at: datetime
    created_by: int | None
    expiry_status: str | None = None
    days_to_expiry: int | None = None
    duplicate_of: int | None = None


class DocumentApprovalOut(ORMModel):
    id: int
    document_id: int
    action: str
    remarks: str | None
    acted_by: int | None
    acted_by_name: str | None = None
    acted_at: datetime


class RequirementStatus(BaseModel):
    category_id: int
    code: str
    name: str
    is_mandatory: bool
    requires_expiry: bool
    requires_number: bool
    allowed_extensions: list[str] | None
    document: DocumentOut | None
