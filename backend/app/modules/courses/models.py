"""Course sales (Section 18): course builder, catalog, coupons, orders and enrolments.

An order carries the payment states (pending, paid, failed). An enrolment exists only once an
order is paid, or straight away for a free course, so it starts Active.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, Money, TimestampMixin, fk, str_enum


class CourseType(StrEnum):
    RECORDED = "recorded"
    LIVE_BATCH = "live_batch"
    HYBRID = "hybrid"
    TEST_SERIES = "test_series"
    STUDY_MATERIAL = "study_material"


class CourseStatus(StrEnum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    UNPUBLISHED = "unpublished"
    ARCHIVED = "archived"


class CompletionRule(StrEnum):
    ALL_LESSONS = "all_lessons"
    FINAL_EXAM = "final_exam"
    ATTENDANCE = "attendance"


class LessonType(StrEnum):
    VIDEO = "video"
    PDF = "pdf"
    NOTES = "notes"
    QUIZ = "quiz"
    LIVE_CLASS = "live_class"


class BatchStatus(StrEnum):
    OPEN = "open"
    SOLD_OUT = "sold_out"
    STARTED = "started"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DiscountType(StrEnum):
    PERCENT = "percent"
    FLAT = "flat"


class OrderStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    EXPIRED = "expired"  # seat hold ran out before payment


class EnrollmentStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    EXPIRED = "expired"
    REFUNDED = "refunded"


class Course(IdMixin, TimestampMixin, Base):
    """Spec table 26."""

    __tablename__ = "courses"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    subtitle: Mapped[str | None] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(100), index=True)
    class_level: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(40), default="English")
    type: Mapped[CourseType] = mapped_column(str_enum(CourseType), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    outcomes: Mapped[list[str]] = mapped_column(JSON, default=list)  # what students will learn
    prerequisites: Mapped[str | None] = mapped_column(Text)
    thumbnail_path: Mapped[str | None] = mapped_column(String(500))
    promo_video_id: Mapped[str | None] = mapped_column(String(100))
    price: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))  # 0 = free
    sale_price: Mapped[Decimal | None] = mapped_column(Money)
    sale_ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    access_days: Mapped[int | None] = mapped_column(Integer)  # None = lifetime
    completion_rule: Mapped[CompletionRule] = mapped_column(
        str_enum(CompletionRule), default=CompletionRule.ALL_LESSONS
    )
    completion_threshold: Mapped[int | None] = mapped_column(SmallInteger)  # e.g. attendance %
    final_exam_id: Mapped[int | None] = fk("exams.id", nullable=True)
    status: Mapped[CourseStatus] = mapped_column(
        str_enum(CourseStatus), default=CourseStatus.DRAFT, index=True
    )
    admin_note: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0"))
    rating_count: Mapped[int] = mapped_column(Integer, default=0)


class CourseSection(IdMixin, Base):
    """Spec table 27."""

    __tablename__ = "course_sections"

    course_id: Mapped[int] = fk("courses.id", ondelete="CASCADE")
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class Lesson(IdMixin, TimestampMixin, Base):
    """Spec table 28. Videos live on the video host; only their ID is stored here."""

    __tablename__ = "lessons"

    section_id: Mapped[int] = fk("course_sections.id", ondelete="CASCADE")
    title: Mapped[str] = mapped_column(String(200))
    type: Mapped[LessonType] = mapped_column(str_enum(LessonType))
    video_id: Mapped[str | None] = mapped_column(String(100))
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    file_path: Mapped[str | None] = mapped_column(String(500))
    content: Mapped[str | None] = mapped_column(Text)  # notes
    exam_id: Mapped[int | None] = fk("exams.id", nullable=True)
    live_class_id: Mapped[int | None] = fk("live_classes.id", nullable=True)
    is_free_preview: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class CourseBatch(IdMixin, TimestampMixin, Base):
    """Spec table 29. Live batch courses only."""

    __tablename__ = "course_batches"

    course_id: Mapped[int] = fk("courses.id", ondelete="CASCADE")
    name: Mapped[str] = mapped_column(String(120))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    schedule: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    seat_limit: Mapped[int] = mapped_column(Integer)
    seats_sold: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[BatchStatus] = mapped_column(str_enum(BatchStatus), default=BatchStatus.OPEN)


class Coupon(IdMixin, TimestampMixin, Base):
    """Spec table 30. No rows in coupon_courses = every course in the coupon's scope."""

    __tablename__ = "coupons"

    code: Mapped[str] = mapped_column(String(40), unique=True)  # stored upper-case
    created_by_id: Mapped[int] = fk("users.id")
    teacher_profile_id: Mapped[int | None] = fk("teacher_profiles.id", nullable=True)
    discount_type: Mapped[DiscountType] = mapped_column(str_enum(DiscountType))
    value: Mapped[Decimal] = mapped_column(Money)
    valid_from: Mapped[datetime] = mapped_column(DateTime)
    valid_to: Mapped[datetime] = mapped_column(DateTime)
    max_uses: Mapped[int | None] = mapped_column(Integer)
    max_uses_per_student: Mapped[int] = mapped_column(SmallInteger, default=1)
    times_used: Mapped[int] = mapped_column(Integer, default=0)
    min_price: Mapped[Decimal | None] = mapped_column(Money)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class CouponCourse(IdMixin, Base):
    __tablename__ = "coupon_courses"
    __table_args__ = (UniqueConstraint("coupon_id", "course_id", name="uq_coupon_courses_pair"),)

    coupon_id: Mapped[int] = fk("coupons.id", ondelete="CASCADE")
    course_id: Mapped[int] = fk("courses.id", ondelete="CASCADE")


class CourseOrder(IdMixin, TimestampMixin, Base):
    """Spec table 31."""

    __tablename__ = "course_orders"

    student_id: Mapped[int] = fk("users.id")
    course_id: Mapped[int] = fk("courses.id")
    batch_id: Mapped[int | None] = fk("course_batches.id", nullable=True)
    list_price: Mapped[Decimal] = mapped_column(Money)
    coupon_id: Mapped[int | None] = fk("coupons.id", nullable=True)
    discount_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    amount_paid: Mapped[Decimal] = mapped_column(Money)
    gst_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    status: Mapped[OrderStatus] = mapped_column(
        str_enum(OrderStatus), default=OrderStatus.PENDING, index=True
    )
    seat_hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime)


class Enrollment(IdMixin, TimestampMixin, Base):
    """Spec table 32. Renewal or a repeat purchase reactivates the same row."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enrollments_pair"),)

    student_id: Mapped[int] = fk("users.id")
    course_id: Mapped[int] = fk("courses.id")
    batch_id: Mapped[int | None] = fk("course_batches.id", nullable=True)
    order_id: Mapped[int | None] = fk("course_orders.id", nullable=True)  # None for free courses
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    progress_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    status: Mapped[EnrollmentStatus] = mapped_column(
        str_enum(EnrollmentStatus), default=EnrollmentStatus.ACTIVE, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class LessonProgress(IdMixin, TimestampMixin, Base):
    """Spec table 33."""

    __tablename__ = "lesson_progress"
    __table_args__ = (
        UniqueConstraint("enrollment_id", "lesson_id", name="uq_lesson_progress_pair"),
    )

    enrollment_id: Mapped[int] = fk("enrollments.id", ondelete="CASCADE")
    lesson_id: Mapped[int] = fk("lessons.id", ondelete="CASCADE")
    watched_seconds: Mapped[int] = mapped_column(Integer, default=0)
    last_position_seconds: Mapped[int] = mapped_column(Integer, default=0)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class CourseReview(IdMixin, TimestampMixin, Base):
    """Spec table 34."""

    __tablename__ = "course_reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),)

    enrollment_id: Mapped[int] = fk("enrollments.id", ondelete="CASCADE", unique=True)
    course_id: Mapped[int] = fk("courses.id")
    student_id: Mapped[int] = fk("users.id")
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)


class LessonQuestion(IdMixin, TimestampMixin, Base):
    """Spec table 35. Student Q&A on a lesson."""

    __tablename__ = "lesson_questions"

    lesson_id: Mapped[int] = fk("lessons.id", ondelete="CASCADE")
    student_id: Mapped[int] = fk("users.id")
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    answered_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)
