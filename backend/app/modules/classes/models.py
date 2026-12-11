"""Live online classes on Google Meet or Zoom (Section 14)."""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Index, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum

if TYPE_CHECKING:
    from app.modules.teachers.models import TeacherProfile
    from app.modules.users.models import User


class ClassPlatform(StrEnum):
    GOOGLE_MEET = "google_meet"
    ZOOM = "zoom"


class ClassStatus(StrEnum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class LiveClass(IdMixin, TimestampMixin, Base):
    """Spec table 14. Rescheduling moves `starts_at` and stamps `rescheduled_at`.

    `status` is moved along by the class-status job; responses use
    classes.service.display_status(), so they are right even between job runs.
    """

    __tablename__ = "live_classes"
    __table_args__ = (Index("ix_live_classes_teacher_time", "teacher_profile_id", "starts_at"),)

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    course_batch_id: Mapped[int | None] = fk("course_batches.id", nullable=True)  # Section 18
    title: Mapped[str] = mapped_column(String(200))
    topic: Mapped[str | None] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # starts_at + duration
    duration_minutes: Mapped[int] = mapped_column(SmallInteger)
    platform: Mapped[ClassPlatform] = mapped_column(str_enum(ClassPlatform))
    meeting_url: Mapped[str] = mapped_column(String(500))  # meet.google.com or zoom.us only
    meeting_id: Mapped[str | None] = mapped_column(String(50))
    passcode: Mapped[str | None] = mapped_column(String(50))
    link_auto_created: Mapped[bool] = mapped_column(Boolean, default=False)
    # What integrations.meetings.fetch_participants needs to find the meeting again.
    provider_ref: Mapped[str | None] = mapped_column(String(255))
    recording_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[ClassStatus] = mapped_column(
        str_enum(ClassStatus), default=ClassStatus.SCHEDULED, index=True
    )
    cancel_reason: Mapped[str | None] = mapped_column(String(255))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)
    rescheduled_at: Mapped[datetime | None] = mapped_column(DateTime)
    series_id: Mapped[str | None] = mapped_column(String(36), index=True)  # recurring classes
    # Set by jobs so each runs once per class.
    reminder_60_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    reminder_10_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    attendance_finalized_at: Mapped[datetime | None] = mapped_column(DateTime)

    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")
    invitees: Mapped[list["ClassInvitee"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ClassInvitee.id"
    )
    materials: Mapped[list["ClassMaterial"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ClassMaterial.id"
    )


class ClassInvitee(IdMixin, Base):
    """Spec table 15. Only these students see the class and can join it."""

    __tablename__ = "class_invitees"
    __table_args__ = (UniqueConstraint("class_id", "student_id", name="uq_class_invitees_pair"),)

    class_id: Mapped[int] = fk("live_classes.id", ondelete="CASCADE")
    student_id: Mapped[int] = fk("users.id")

    student: Mapped["User"] = relationship(lazy="selectin")


class ClassMaterial(IdMixin, TimestampMixin, Base):
    """Spec table 16. Either an uploaded file (stored privately) or a link."""

    __tablename__ = "class_materials"

    class_id: Mapped[int] = fk("live_classes.id", ondelete="CASCADE")
    title: Mapped[str] = mapped_column(String(200))
    file_path: Mapped[str | None] = mapped_column(String(500))
    original_name: Mapped[str | None] = mapped_column(String(255))
    url: Mapped[str | None] = mapped_column(String(500))
