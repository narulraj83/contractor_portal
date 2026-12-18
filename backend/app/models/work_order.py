"""Work orders, their assignment/acknowledgement records and extensions."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import AuditMixin, Base, ContractorRefMixin, OrgRefMixin, SoftDeleteMixin
from app.models.enums import WorkOrderStatus


class WorkOrder(OrgRefMixin, ContractorRefMixin, AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "work_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_number: Mapped[str] = mapped_column(String(50), unique=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    legal_entity_id: Mapped[int] = mapped_column(ForeignKey("legal_entities.id"))
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), index=True)
    contractor_id: Mapped[int | None] = mapped_column(ForeignKey("contractors.id"), index=True)
    department: Mapped[str | None] = mapped_column(String(100))
    work_description: Mapped[str] = mapped_column(Text)
    work_order_type: Mapped[str | None] = mapped_column(String(50))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date, index=True)
    original_end_date: Mapped[date] = mapped_column(Date)
    contract_value: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    approved_manpower: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default=WorkOrderStatus.CREATED, index=True)
    remarks: Mapped[str | None] = mapped_column(Text)

    assignments: Mapped[list[WorkOrderAssignment]] = relationship(
        back_populates="work_order", order_by="WorkOrderAssignment.id"
    )
    extensions: Mapped[list[WorkOrderExtension]] = relationship(
        back_populates="work_order", order_by="WorkOrderExtension.id"
    )


class WorkOrderAssignment(Base):
    """Assignment of a work order to a contractor and the contractor's acknowledgement."""

    __tablename__ = "work_order_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), index=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("contractors.id"), index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime)
    assigned_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)
    acknowledged_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acknowledgement_remarks: Mapped[str | None] = mapped_column(Text)
    is_current: Mapped[bool] = mapped_column(default=True)
    work_order: Mapped[WorkOrder] = relationship(back_populates="assignments")


class WorkOrderExtension(Base):
    __tablename__ = "work_order_extensions"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), index=True)
    previous_end_date: Mapped[date] = mapped_column(Date)
    new_end_date: Mapped[date] = mapped_column(Date)
    previous_manpower: Mapped[int] = mapped_column(Integer)
    new_manpower: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    extended_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    extended_at: Mapped[datetime] = mapped_column(DateTime)
    work_order: Mapped[WorkOrder] = relationship(back_populates="extensions")
