"""Contractor statutory licences and renewal applications (renewals keep the history)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import AuditMixin, Base, ContractorRefMixin, OrgRefMixin, SoftDeleteMixin
from app.models.enums import ApprovalStatus


class ContractorLicence(OrgRefMixin, ContractorRefMixin, AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "contractor_licences"
    __table_args__ = (UniqueConstraint("licence_type", "licence_number", "unit_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("contractors.id"), index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    legal_entity_id: Mapped[int] = mapped_column(ForeignKey("legal_entities.id"))
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), index=True)
    licence_number: Mapped[str] = mapped_column(String(60))
    licence_type: Mapped[str] = mapped_column(String(50), index=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date, index=True)
    approved_manpower: Mapped[int] = mapped_column(Integer, default=0)
    work_location: Mapped[str | None] = mapped_column(String(300))
    remarks: Mapped[str | None] = mapped_column(Text)
    approval_status: Mapped[str] = mapped_column(String(20), default=ApprovalStatus.DRAFT, index=True)
    review_remarks: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    renewal_count: Mapped[int] = mapped_column(Integer, default=0)

    renewals: Mapped[list[LicenceRenewal]] = relationship(
        back_populates="licence", order_by="LicenceRenewal.id"
    )


class LicenceRenewal(ContractorRefMixin, AuditMixin, Base):
    __tablename__ = "licence_renewals"
    id: Mapped[int] = mapped_column(primary_key=True)
    licence_id: Mapped[int] = mapped_column(ForeignKey("contractor_licences.id"), index=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("contractors.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default=ApprovalStatus.DRAFT, index=True)

    # Snapshot of the licence before renewal (history)
    previous_licence_number: Mapped[str] = mapped_column(String(60))
    previous_issue_date: Mapped[date] = mapped_column(Date)
    previous_expiry_date: Mapped[date] = mapped_column(Date)
    previous_approved_manpower: Mapped[int] = mapped_column(Integer)

    # Proposed renewal values
    new_licence_number: Mapped[str] = mapped_column(String(60))
    new_issue_date: Mapped[date] = mapped_column(Date)
    new_expiry_date: Mapped[date] = mapped_column(Date)
    new_approved_manpower: Mapped[int] = mapped_column(Integer)
    issuing_authority: Mapped[str | None] = mapped_column(String(200))
    work_location: Mapped[str | None] = mapped_column(String(300))
    application_remarks: Mapped[str | None] = mapped_column(Text)

    review_remarks: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    licence: Mapped[ContractorLicence] = relationship(back_populates="renewals")
