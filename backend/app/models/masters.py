"""Organisation masters (client → legal entity → unit) and configurable lookups."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import ActiveMixin, AuditMixin, Base


class Client(AuditMixin, ActiveMixin, Base):
    __tablename__ = "clients"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    external_code: Mapped[str | None] = mapped_column(String(50), index=True)
    legal_entities: Mapped[list[LegalEntity]] = relationship(back_populates="client")


class LegalEntity(AuditMixin, ActiveMixin, Base):
    __tablename__ = "legal_entities"
    __table_args__ = (UniqueConstraint("client_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200))
    external_code: Mapped[str | None] = mapped_column(String(50))
    client: Mapped[Client] = relationship(back_populates="legal_entities")
    units: Mapped[list[Unit]] = relationship(back_populates="legal_entity")


class Unit(AuditMixin, ActiveMixin, Base):
    __tablename__ = "units"
    __table_args__ = (UniqueConstraint("legal_entity_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    legal_entity_id: Mapped[int] = mapped_column(ForeignKey("legal_entities.id"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str | None] = mapped_column(String(100))
    external_code: Mapped[str | None] = mapped_column(String(50))
    legal_entity: Mapped[LegalEntity] = relationship(back_populates="units")


class LookupValue(AuditMixin, ActiveMixin, Base):
    """Configurable value lists. `attributes` holds per-category flags, e.g. LICENCE_TYPE
    {"mandatory": true} — a mandatory licence type must be valid before deployment."""

    __tablename__ = "lookup_values"
    __table_args__ = (UniqueConstraint("category", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    code: Mapped[str] = mapped_column(String(50))
    label: Mapped[str] = mapped_column(String(150))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    attributes: Mapped[dict | None] = mapped_column(JSON)
