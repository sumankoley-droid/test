"""Attendance and leave (Section 17).

Every invitee of a completed class has an AttendanceRecord: students who never joined are
marked Absent (or Excused, with approved leave) by the class-status job. Attendance % is
(present + late) / (classes held - excused).
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum

if TYPE_CHECKING:
    from app.modules.classes.models import LiveClass
    from app.modules.teachers.models import TeacherProfile
    from app.modules.users.models import User


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    EXCUSED = "excused"


ATTENDED_STATUSES = (AttendanceStatus.PRESENT, AttendanceStatus.LATE)


class AttendanceSource(StrEnum):
    JOIN = "join"  # the student clicked Join
    QR = "qr"  # the student scanned the class QR code
    TEACHER = "teacher"  # marked or corrected by the teacher
    ADMIN = "admin"
    IMPORT = "import"  # Meet or Zoom participant report
    LEAVE = "leave"  # approved leave
    SYSTEM = "system"  # not marked when the class ended: absent


class LeaveStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"  # withdrawn by the student


class AttendanceRecord(IdMixin, TimestampMixin, Base):
    """Spec table 17."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("class_id", "student_id", name="uq_attendance_records_pair"),
    )

    class_id: Mapped[int] = fk("live_classes.id", ondelete="CASCADE")
    student_id: Mapped[int] = fk("users.id")
    status: Mapped[AttendanceStatus] = mapped_column(str_enum(AttendanceStatus))
    source: Mapped[AttendanceSource] = mapped_column(
        str_enum(AttendanceSource), default=AttendanceSource.SYSTEM
    )
    join_time: Mapped[datetime | None] = mapped_column(DateTime)
    marked_by_id: Mapped[int | None] = fk("users.id", nullable=True)  # None = automatic
    edited_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime)

    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")


class AttendanceChange(IdMixin, Base):
    """Every attendance change, with who made it and when (Section 17.6)."""

    __tablename__ = "attendance_changes"

    record_id: Mapped[int] = fk("attendance_records.id", ondelete="CASCADE")
    old_status: Mapped[AttendanceStatus | None] = mapped_column(str_enum(AttendanceStatus))
    new_status: Mapped[AttendanceStatus] = mapped_column(str_enum(AttendanceStatus))
    source: Mapped[AttendanceSource] = mapped_column(
        str_enum(AttendanceSource), default=AttendanceSource.SYSTEM
    )
    changed_by_id: Mapped[int | None] = fk("users.id", nullable=True)  # None = the system
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    note: Mapped[str | None] = mapped_column(String(255))

    record: Mapped["AttendanceRecord"] = relationship(lazy="selectin")
    changed_by: Mapped["User | None"] = relationship(lazy="selectin")


class LeaveRequest(IdMixin, TimestampMixin, Base):
    """Spec table 18. For one class, or for all of one teacher's classes on a date.
    Approved leave marks those classes Excused."""

    __tablename__ = "leave_requests"

    student_id: Mapped[int] = fk("users.id")
    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    class_id: Mapped[int | None] = fk("live_classes.id", nullable=True)
    leave_date: Mapped[date | None] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[LeaveStatus] = mapped_column(
        str_enum(LeaveStatus), default=LeaveStatus.PENDING, index=True
    )
    teacher_note: Mapped[str | None] = mapped_column(String(255))
    decided_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)

    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")
    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")
    live_class: Mapped["LiveClass | None"] = relationship(lazy="selectin")


class AttendanceAlert(IdMixin, Base):
    """A low-attendance alert already sent, so a student hears it at most once a month per
    teacher (Section 17.6)."""

    __tablename__ = "attendance_alerts"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "teacher_profile_id", "period", name="uq_attendance_alerts_period"
        ),
    )

    student_id: Mapped[int] = fk("users.id", ondelete="CASCADE")
    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", ondelete="CASCADE")
    period: Mapped[str] = mapped_column(String(7))  # YYYY-MM, platform time zone
    percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
