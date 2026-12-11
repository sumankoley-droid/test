from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Index, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum


class Notification(IdMixin, TimestampMixin, Base):
    """Spec table 13. In-app alerts; email and SMS copies go through OutboundMessage."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read"),)

    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE")
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(500))  # a frontend path, e.g. /student/bookings
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)


class Channel(StrEnum):
    EMAIL = "email"
    SMS = "sms"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class OutboundMessage(IdMixin, TimestampMixin, Base):
    """Email and SMS outbox (Section 9). Rows are written in the same transaction as the action
    they report, then sent by the deliver-messages job, so a rolled-back action sends nothing."""

    __tablename__ = "outbound_messages"

    channel: Mapped[Channel] = mapped_column(str_enum(Channel))
    recipient: Mapped[str] = mapped_column(String(255))  # email address or phone number
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int | None] = fk(
        "users.id", nullable=True, ondelete="SET NULL"
    )  # None: a parent
    status: Mapped[DeliveryStatus] = mapped_column(
        str_enum(DeliveryStatus), default=DeliveryStatus.PENDING, index=True
    )
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
