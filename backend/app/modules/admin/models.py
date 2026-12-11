from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin, fk


class PlatformSetting(IdMixin, TimestampMixin, Base):
    """Admin-editable settings: commission rates, refund window, late fee, attendance minimum...

    Keys are documented in docs/ARCHITECTURE.md.
    """

    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), unique=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_by_id: Mapped[int | None] = fk("users.id", nullable=True)
