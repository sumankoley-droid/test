"""Meeting accounts connected by teachers (Section 14.3, Option 2)."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum


class MeetingProvider(StrEnum):
    GOOGLE = "google"
    ZOOM = "zoom"


class MeetingAccount(IdMixin, TimestampMixin, Base):
    """Google: the teacher's own account, connected with OAuth (refresh token stored encrypted).
    Zoom: meetings are made through the platform's Zoom app; this row only records the
    teacher's Zoom user email, so meetings are hosted by them instead of the app's owner."""

    __tablename__ = "meeting_accounts"
    __table_args__ = (
        UniqueConstraint(
            "teacher_profile_id", "provider", name="uq_meeting_accounts_teacher_provider"
        ),
    )

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", ondelete="CASCADE")
    provider: Mapped[MeetingProvider] = mapped_column(str_enum(MeetingProvider))
    account_email: Mapped[str | None] = mapped_column(String(255))
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text)  # Google only
    connected_at: Mapped[datetime] = mapped_column(DateTime)
