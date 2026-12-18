"""Contractor registration, contacts, client mapping and approval history."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import ActiveMixin, AuditMixin, Base, EncryptedString, OrgRefMixin, SoftDeleteMixin
from app.models.enums import ContractorStatus


class Contractor(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "contractors"
    __table_args__ = (
        Index("ix_contractors_pan", "pan"),
        Index("ix_contractors_gstin", "gstin"),
        Index("ix_contractors_registration_number", "registration_number"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    reference_no: Mapped[str] = mapped_column(String(30), unique=True)
    external_code: Mapped[str | None] = mapped_column(String(50), index=True)  # CLMS CONTCODE
    status: Mapped[str] = mapped_column(String(20), default=ContractorStatus.DRAFT, index=True)

    # Company information
    name: Mapped[str] = mapped_column(String(200), index=True)
    company_type: Mapped[str | None] = mapped_column(String(50))
    registration_number: Mapped[str | None] = mapped_column(String(50))
    pan: Mapped[str | None] = mapped_column(String(10))
    gstin: Mapped[str | None] = mapped_column(String(15))
    registered_address: Mapped[str | None] = mapped_column(String(500))
    communication_address: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    pin_code: Mapped[str | None] = mapped_column(String(6))

    # Bank information (account number encrypted at rest)
    bank_name: Mapped[str | None] = mapped_column(String(150))
    bank_branch: Mapped[str | None] = mapped_column(String(150))
    account_holder: Mapped[str | None] = mapped_column(String(150))
    account_number: Mapped[str | None] = mapped_column(EncryptedString)
    ifsc_code: Mapped[str | None] = mapped_column(String(11))

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", use_alter=True))
    last_remarks: Mapped[str | None] = mapped_column(Text)

    contacts: Mapped[list[ContractorContact]] = relationship(
        back_populates="contractor", cascade="all, delete-orphan", lazy="selectin"
    )
    mappings: Mapped[list[ContractorClientMapping]] = relationship(
        back_populates="contractor", cascade="all, delete-orphan", lazy="selectin"
    )
    approvals: Mapped[list[ContractorApproval]] = relationship(
        back_populates="contractor",
        order_by="ContractorApproval.id",
        cascade="all, delete-orphan",
    )


class ContractorContact(AuditMixin, Base):
    __tablename__ = "contractor_contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int] = mapped_column(
        ForeignKey("contractors.id", ondelete="CASCADE"), index=True
    )
    contact_person: Mapped[str] = mapped_column(String(150))
    designation: Mapped[str | None] = mapped_column(String(100))
    mobile: Mapped[str] = mapped_column(String(15))
    email: Mapped[str] = mapped_column(String(254))
    alternate_mobile: Mapped[str | None] = mapped_column(String(15))
    is_primary: Mapped[bool] = mapped_column(default=True)
    contractor: Mapped[Contractor] = relationship(back_populates="contacts")


class ContractorClientMapping(OrgRefMixin, AuditMixin, ActiveMixin, Base):
    __tablename__ = "contractor_client_mapping"
    __table_args__ = (UniqueConstraint("contractor_id", "unit_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int] = mapped_column(
        ForeignKey("contractors.id", ondelete="CASCADE"), index=True
    )
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    legal_entity_id: Mapped[int] = mapped_column(ForeignKey("legal_entities.id"), index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), index=True)
    contractor_category: Mapped[str | None] = mapped_column(String(50))
    service_type: Mapped[str | None] = mapped_column(String(50))
    contractor: Mapped[Contractor] = relationship(back_populates="mappings")


class ContractorApproval(Base):
    """Workflow history: every status transition of a registration."""

    __tablename__ = "contractor_approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int] = mapped_column(
        ForeignKey("contractors.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[str] = mapped_column(String(30))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    remarks: Mapped[str | None] = mapped_column(Text)
    acted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acted_at: Mapped[datetime] = mapped_column(DateTime)
    contractor: Mapped[Contractor] = relationship(back_populates="approvals")
