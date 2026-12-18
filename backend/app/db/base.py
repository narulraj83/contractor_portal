"""Declarative base, naming convention (portable to MySQL) and common mixins."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, MetaData, String, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column, relationship

from app.core.security import decrypt_value, encrypt_value, utcnow

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class EncryptedString(TypeDecorator):
    """Transparent Fernet encryption for personal / financial identifiers."""

    impl = String(512)
    cache_ok = True

    def process_bind_param(self, value, dialect):  # noqa: ARG002
        return encrypt_value(value)

    def process_result_value(self, value, dialect):  # noqa: ARG002
        return decrypt_value(value)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class AuditMixin(TimestampMixin):
    @declared_attr
    def created_by(cls) -> Mapped[int | None]:  # noqa: N805
        return mapped_column(Integer, ForeignKey("users.id", use_alter=True), nullable=True)

    @declared_attr
    def updated_by(cls) -> Mapped[int | None]:  # noqa: N805
        return mapped_column(Integer, ForeignKey("users.id", use_alter=True), nullable=True)


class ActiveMixin:
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SoftDeleteMixin:
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class OrgRefMixin:
    """Read-only relationships to client / legal entity / unit (and contractor when present),
    exposing *_name properties for API serialisation."""

    @declared_attr
    def client(cls):  # noqa: N805
        return relationship("Client", foreign_keys=[cls.client_id], viewonly=True, lazy="joined")

    @declared_attr
    def legal_entity(cls):  # noqa: N805
        return relationship("LegalEntity", foreign_keys=[cls.legal_entity_id], viewonly=True, lazy="joined")

    @declared_attr
    def unit(cls):  # noqa: N805
        return relationship("Unit", foreign_keys=[cls.unit_id], viewonly=True, lazy="joined")

    @property
    def client_name(self) -> str | None:
        return self.client.name if self.client else None

    @property
    def legal_entity_name(self) -> str | None:
        return self.legal_entity.name if self.legal_entity else None

    @property
    def unit_name(self) -> str | None:
        return self.unit.name if self.unit else None


class ContractorRefMixin:
    @declared_attr
    def contractor(cls):  # noqa: N805
        return relationship("Contractor", foreign_keys=[cls.contractor_id], viewonly=True, lazy="joined")

    @property
    def contractor_name(self) -> str | None:
        return self.contractor.name if self.contractor else None

    @property
    def contractor_reference_no(self) -> str | None:
        return self.contractor.reference_no if self.contractor else None


REF_ATTRS = ("client", "legal_entity", "unit", "contractor", "current_work_order", "work_order")


def expire_refs(session, obj) -> None:
    """Reload read-only name relationships after their foreign keys changed in this session."""
    names = [a for a in REF_ATTRS if hasattr(type(obj), a)]
    if names:
        session.flush()
        session.expire(obj, names)
