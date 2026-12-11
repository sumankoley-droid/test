"""Certificate templates, issued certificates and public verification (Section 15)."""

from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, Date, DateTime, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum

if TYPE_CHECKING:
    from app.modules.teachers.models import TeacherProfile
    from app.modules.users.models import User


class CertificateType(StrEnum):
    COURSE_COMPLETION = "course_completion"
    TEST_ACHIEVEMENT = "test_achievement"
    MERIT = "merit"
    PARTICIPATION = "participation"


class CertificateStatus(StrEnum):
    VALID = "valid"
    REVOKED = "revoked"


class CertificateTemplate(IdMixin, TimestampMixin, Base):
    """Spec table 19. At most one active template per certificate type."""

    __tablename__ = "certificate_templates"

    type: Mapped[CertificateType] = mapped_column(str_enum(CertificateType), index=True)
    name: Mapped[str] = mapped_column(String(120))
    layout: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # see TemplateLayout
    background_path: Mapped[str | None] = mapped_column(String(500))
    logo_path: Mapped[str | None] = mapped_column(String(500))
    signature_path: Mapped[str | None] = mapped_column(String(500))  # authorised signatory
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Certificate(IdMixin, TimestampMixin, Base):
    """Spec table 20. One per student per course, booking or exam (MySQL allows repeated NULLs)."""

    __tablename__ = "certificates"
    __table_args__ = (
        UniqueConstraint("student_id", "type", "booking_id", name="uq_certificates_booking"),
        UniqueConstraint("student_id", "type", "exam_id", name="uq_certificates_exam"),
        UniqueConstraint("student_id", "type", "enrollment_id", name="uq_certificates_enrollment"),
    )

    number: Mapped[str] = mapped_column(String(30), unique=True)  # e.g. TH-2026-000123
    student_id: Mapped[int] = fk("users.id")
    type: Mapped[CertificateType] = mapped_column(str_enum(CertificateType))
    template_id: Mapped[int | None] = fk("certificate_templates.id", nullable=True)
    teacher_profile_id: Mapped[int | None] = fk("teacher_profiles.id", nullable=True)
    booking_id: Mapped[int | None] = fk("bookings.id", nullable=True)
    exam_id: Mapped[int | None] = fk("exams.id", nullable=True)
    enrollment_id: Mapped[int | None] = fk("enrollments.id", nullable=True)
    title: Mapped[str] = mapped_column(String(255))  # course, subject or test name
    score_text: Mapped[str | None] = mapped_column(String(100))
    grade: Mapped[str | None] = mapped_column(String(10))
    rank: Mapped[int | None] = mapped_column(SmallInteger)  # merit certificates: 1, 2 or 3
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    issued_by_id: Mapped[int | None] = fk("users.id", nullable=True)  # None = issued automatically
    status: Mapped[CertificateStatus] = mapped_column(
        str_enum(CertificateStatus), default=CertificateStatus.VALID
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    revoked_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(255))
    pdf_path: Mapped[str | None] = mapped_column(String(500))  # unused: PDFs are drawn on demand

    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")
    teacher_profile: Mapped["TeacherProfile | None"] = relationship(lazy="selectin")
