"""Declarative base, shared column helpers and conventions for every model.

Conventions
- Primary keys are BIGINT (INTEGER on SQLite so test databases still autoincrement).
- DATETIME columns store naive UTC (see app.core.clock.utcnow).
- Enums are stored as VARCHAR, so adding a value never needs an ALTER TABLE.
- Money is DECIMAL(10, 2) in INR.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Integer, MetaData, Numeric
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.clock import utcnow

# Stable constraint names, so Alembic migrations are deterministic on MySQL.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

BigId = BigInteger().with_variant(Integer(), "sqlite")
Money = Numeric(10, 2)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdMixin:
    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True, sort_order=-100)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False, sort_order=100
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False, sort_order=101
    )


def fk(
    target: str,
    *,
    nullable: bool = False,
    ondelete: str | None = None,
    unique: bool = False,
) -> Any:
    """A BIGINT foreign-key column, indexed (or unique)."""
    return mapped_column(
        BigId,
        ForeignKey(target, ondelete=ondelete),
        nullable=nullable,
        unique=unique,
        index=not unique,
    )


def str_enum(enum_cls: type[StrEnum], length: int = 32) -> Enum:
    """Store a StrEnum's values as VARCHAR."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
    )
