from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Date, DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, Money, TimestampMixin, fk, str_enum

if TYPE_CHECKING:
    from app.modules.reviews.models import Review
    from app.modules.teachers.models import TeacherProfile
    from app.modules.users.models import User


class BookingStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


# A student may hold only one of these per teacher (Section 5).
ACTIVE_BOOKING_STATUSES = (BookingStatus.PENDING, BookingStatus.ACCEPTED)
# Contact details are shared only from acceptance on (Section 4).
CONTACT_VISIBLE_STATUSES = (BookingStatus.ACCEPTED, BookingStatus.COMPLETED)


class LessonMode(StrEnum):
    ONLINE = "online"
    OFFLINE = "offline"


class FeePlan(StrEnum):
    """How a booking is billed (Section 16.2). The teacher picks it when accepting."""

    MONTHLY = "monthly"  # a due every month
    ONE_TIME = "one_time"  # a short course: one due, created on acceptance
    PER_CLASS = "per_class"  # a due every month for the classes attended the month before


class Booking(IdMixin, TimestampMixin, Base):
    """Spec table 3. A student's tuition request to one teacher (Section 4)."""

    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_student_teacher_status", "student_id", "teacher_profile_id", "status"),
    )

    student_id: Mapped[int] = fk("users.id")
    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    subject: Mapped[str] = mapped_column(String(100))
    class_level: Mapped[str] = mapped_column(String(100))  # class or board
    mode: Mapped[LessonMode] = mapped_column(str_enum(LessonMode))
    preferred_days: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_time: Mapped[str] = mapped_column(String(50))
    start_date: Mapped[date] = mapped_column(Date)
    message: Mapped[str | None] = mapped_column(Text)

    status: Mapped[BookingStatus] = mapped_column(
        str_enum(BookingStatus), default=BookingStatus.PENDING, index=True
    )
    teacher_note: Mapped[str | None] = mapped_column(Text)
    # Copied from the teacher's profile on acceptance: the monthly, one-time or per-class fee.
    fee_plan: Mapped[FeePlan | None] = mapped_column(str_enum(FeePlan))
    fee_amount: Mapped[Decimal | None] = mapped_column(Money)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancelled_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(255))

    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")
    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")
    review: Mapped["Review | None"] = relationship(back_populates="booking", lazy="selectin")
