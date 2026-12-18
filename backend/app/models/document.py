"""Central, versioned document store with configurable categories and approvals."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import ActiveMixin, AuditMixin, Base, ContractorRefMixin, SoftDeleteMixin
from app.models.enums import DocumentStatus


class DocumentCategory(AuditMixin, ActiveMixin, Base):
    """Document requirement configuration (CLMS admin maintains these)."""

    __tablename__ = "document_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    entity_type: Mapped[str] = mapped_column(String(20), index=True)  # DocumentEntity
    group_name: Mapped[str] = mapped_column(String(60))  # UI grouping
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_expiry: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_number: Mapped[bool] = mapped_column(Boolean, default=False)
    allowed_extensions: Mapped[list | None] = mapped_column(JSON)
    max_size_mb: Mapped[int | None] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str | None] = mapped_column(String(255))


class ContractorDocument(ContractorRefMixin, AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "contractor_documents"
    __table_args__ = (
        Index("ix_contractor_documents_entity", "entity_type", "entity_id"),
        Index("ix_contractor_documents_chain", "root_document_id", "version"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int | None] = mapped_column(ForeignKey("contractors.id"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("document_categories.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), index=True)

    title: Mapped[str | None] = mapped_column(String(200))
    document_number: Mapped[str | None] = mapped_column(String(80))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True)

    version: Mapped[int] = mapped_column(Integer, default=1)
    root_document_id: Mapped[int | None] = mapped_column(Integer)  # first version's id
    previous_version_id: Mapped[int | None] = mapped_column(ForeignKey("contractor_documents.id"))
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.SUBMITTED, index=True)
    review_remarks: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    # Storage reference (file bytes are never stored in the DB)
    storage_key: Mapped[str] = mapped_column(String(300), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)

    category: Mapped[DocumentCategory] = relationship(lazy="joined")

    @property
    def category_code(self) -> str:
        return self.category.code

    @property
    def category_name(self) -> str:
        return self.category.name

    @property
    def group_name(self) -> str:
        return self.category.group_name


class DocumentApproval(Base):
    __tablename__ = "document_approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("contractor_documents.id"), index=True)
    action: Mapped[str] = mapped_column(String(20))  # SUBMITTED | APPROVED | REJECTED | RESUBMITTED
    remarks: Mapped[str | None] = mapped_column(Text)
    acted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acted_at: Mapped[datetime] = mapped_column(DateTime)
