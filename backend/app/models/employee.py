"""Contractor employees, their work-order deployments and document links."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import AuditMixin, Base, ContractorRefMixin, EncryptedString, OrgRefMixin, SoftDeleteMixin
from app.models.enums import EmployeeStatus


class Employee(OrgRefMixin, ContractorRefMixin, AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("contractor_id", "employee_code"),
        Index("ix_employees_identity_hash", "identity_hash"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("contractors.id"), index=True)
    employee_code: Mapped[str] = mapped_column(String(30))
    external_code: Mapped[str | None] = mapped_column(String(50))

    # Personal
    name: Mapped[str] = mapped_column(String(150), index=True)
    date_of_birth: Mapped[date] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(10))
    father_spouse_name: Mapped[str | None] = mapped_column(String(150))
    mobile: Mapped[str | None] = mapped_column(String(15), index=True)
    email: Mapped[str | None] = mapped_column(String(254))
    address: Mapped[str | None] = mapped_column(String(500))
    emergency_contact_name: Mapped[str | None] = mapped_column(String(150))
    emergency_contact_number: Mapped[str | None] = mapped_column(String(15))

    # Employment
    date_of_joining: Mapped[date] = mapped_column(Date)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"), index=True)
    legal_entity_id: Mapped[int | None] = mapped_column(ForeignKey("legal_entities.id"))
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), index=True)
    department: Mapped[str | None] = mapped_column(String(100))
    designation: Mapped[str | None] = mapped_column(String(100))
    category: Mapped[str | None] = mapped_column(String(50))
    shift: Mapped[str | None] = mapped_column(String(30))
    current_work_order_id: Mapped[int | None] = mapped_column(ForeignKey("work_orders.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default=EmployeeStatus.ACTIVE, index=True)
    exit_date: Mapped[date | None] = mapped_column(Date)
    exit_reason: Mapped[str | None] = mapped_column(String(255))

    # Statutory (encrypted; masked in API responses)
    uan: Mapped[str | None] = mapped_column(EncryptedString)
    esi_number: Mapped[str | None] = mapped_column(EncryptedString)
    id_proof_type: Mapped[str | None] = mapped_column(String(40))
    id_proof_number: Mapped[str | None] = mapped_column(EncryptedString)
    # sha256 of normalised (name|dob|mobile) used for duplicate detection without decrypting
    identity_hash: Mapped[str | None] = mapped_column(String(64))
    uan_hash: Mapped[str | None] = mapped_column(String(64), index=True)

    current_work_order: Mapped["WorkOrder | None"] = relationship(  # noqa: F821
        "WorkOrder", foreign_keys=[current_work_order_id], viewonly=True, lazy="joined"
    )

    @property
    def work_order_number(self) -> str | None:
        return self.current_work_order.work_order_number if self.current_work_order else None

    deployments: Mapped[list[EmployeeWorkOrderMapping]] = relationship(
        back_populates="employee", order_by="EmployeeWorkOrderMapping.id"
    )


class EmployeeWorkOrderMapping(AuditMixin, Base):
    __tablename__ = "employee_work_order_mapping"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), index=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("contractors.id"), index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), index=True)
    from_date: Mapped[date] = mapped_column(Date)
    to_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(default=True, index=True)
    end_reason: Mapped[str | None] = mapped_column(String(30))  # TRANSFER | EXIT | DEACTIVATED
    remarks: Mapped[str | None] = mapped_column(Text)
    employee: Mapped[Employee] = relationship(back_populates="deployments")
    work_order: Mapped["WorkOrder"] = relationship(  # noqa: F821
        "WorkOrder", viewonly=True, lazy="joined"
    )

    @property
    def work_order_number(self) -> str | None:
        return self.work_order.work_order_number if self.work_order else None


class EmployeeDocument(Base):
    """Links an employee to a document record in the central document store."""

    __tablename__ = "employee_documents"
    __table_args__ = (UniqueConstraint("employee_id", "document_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("contractor_documents.id"), index=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime)
