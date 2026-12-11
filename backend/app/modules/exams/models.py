"""Online exams and tests (Section 6). Code says "exam" where the spec says "test", so model
names never clash with pytest's Test* collection."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, fk, str_enum


class ExamStatus(StrEnum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    LIVE = "live"
    CLOSED = "closed"
    RESULTS_PUBLISHED = "results_published"


class QuestionType(StrEnum):
    MCQ_SINGLE = "mcq_single"
    MCQ_MULTIPLE = "mcq_multiple"
    TRUE_FALSE = "true_false"
    FILL_BLANK = "fill_blank"
    SHORT_ANSWER = "short_answer"
    LONG_ANSWER = "long_answer"
    FILE_UPLOAD = "file_upload"


AUTO_GRADED_TYPES = frozenset(
    {
        QuestionType.MCQ_SINGLE,
        QuestionType.MCQ_MULTIPLE,
        QuestionType.TRUE_FALSE,
        QuestionType.FILL_BLANK,
    }
)


class ResultRelease(StrEnum):
    INSTANT = "instant"
    ON_PUBLISH = "on_publish"


# Answered by choosing options (the rest are typed, or a file).
OPTION_TYPES = frozenset(
    {QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTIPLE, QuestionType.TRUE_FALSE}
)
MANUAL_GRADED_TYPES = frozenset(
    {QuestionType.SHORT_ANSWER, QuestionType.LONG_ANSWER, QuestionType.FILE_UPLOAD}
)


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    AUTO_SUBMITTED = "auto_submitted"
    EVALUATED = "evaluated"


class SubmitReason(StrEnum):
    MANUAL = "manual"
    TIME_UP = "time_up"
    TAB_SWITCHES = "tab_switches"
    REMOVED = "removed"  # an admin removed the test


class Exam(IdMixin, TimestampMixin, Base):
    """Spec table 5."""

    __tablename__ = "exams"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(100))
    chapter: Mapped[str | None] = mapped_column(String(150))
    instructions: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int] = mapped_column(SmallInteger)
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    total_marks: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    pass_marks: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    negative_marking: Mapped[bool] = mapped_column(Boolean, default=False)
    negative_marks_per_wrong: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, default=False)
    shuffle_options: Mapped[bool] = mapped_column(Boolean, default=False)
    result_release: Mapped[ResultRelease] = mapped_column(
        str_enum(ResultRelease), default=ResultRelease.INSTANT
    )
    show_correct_answers: Mapped[bool] = mapped_column(Boolean, default=True)
    max_attempts: Mapped[int] = mapped_column(SmallInteger, default=1)
    max_tab_switches: Mapped[int | None] = mapped_column(SmallInteger)  # None = not enforced
    question_paper_path: Mapped[str | None] = mapped_column(String(500))
    question_paper_name: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[ExamStatus] = mapped_column(
        str_enum(ExamStatus), default=ExamStatus.DRAFT, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime)  # Draft -> Scheduled
    results_published_at: Mapped[datetime | None] = mapped_column(DateTime)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime)  # "starts in 1 hour"
    # Removed by an admin as inappropriate: hidden from students, read-only for the teacher.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    removed_reason: Mapped[str | None] = mapped_column(String(1000))
    removed_by_id: Mapped[int | None] = fk("users.id", nullable=True)


class Question(IdMixin, TimestampMixin, Base):
    """Spec table 6. Lives in the teacher's question bank and can be reused across exams."""

    __tablename__ = "questions"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    subject: Mapped[str] = mapped_column(String(100), index=True)
    chapter: Mapped[str | None] = mapped_column(String(150))
    type: Mapped[QuestionType] = mapped_column(str_enum(QuestionType))
    text: Mapped[str] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(String(500))
    marks: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    explanation: Mapped[str | None] = mapped_column(Text)
    accepted_answers: Mapped[list[str] | None] = mapped_column(JSON)  # fill-in-the-blank
    # Deleted from the bank while a test still uses it: hidden, kept for that test's history.
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    options: Mapped[list["QuestionOption"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="QuestionOption.position"
    )

    @property
    def has_image(self) -> bool:
        return self.image_path is not None


class QuestionOption(IdMixin, Base):
    """Spec table 7."""

    __tablename__ = "question_options"

    question_id: Mapped[int] = fk("questions.id", ondelete="CASCADE")
    text: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class ExamQuestion(IdMixin, Base):
    """Spec table 8."""

    __tablename__ = "exam_questions"
    __table_args__ = (UniqueConstraint("exam_id", "question_id", name="uq_exam_questions_pair"),)

    exam_id: Mapped[int] = fk("exams.id", ondelete="CASCADE")
    question_id: Mapped[int] = fk("questions.id")
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class ExamAssignment(IdMixin, TimestampMixin, Base):
    """Spec table 9. Only students with an accepted or completed booking can be assigned."""

    __tablename__ = "exam_assignments"
    __table_args__ = (UniqueConstraint("exam_id", "student_id", name="uq_exam_assignments_pair"),)

    exam_id: Mapped[int] = fk("exams.id", ondelete="CASCADE")
    student_id: Mapped[int] = fk("users.id")


class ExamAttempt(IdMixin, TimestampMixin, Base):
    """Spec table 10. `deadline_at` is the server-side timer; the browser only displays it."""

    __tablename__ = "exam_attempts"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", "attempt_number", name="uq_exam_attempts_number"),
    )

    exam_id: Mapped[int] = fk("exams.id")
    student_id: Mapped[int] = fk("users.id")
    attempt_number: Mapped[int] = mapped_column(SmallInteger, default=1)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    deadline_at: Mapped[datetime] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[AttemptStatus] = mapped_column(
        str_enum(AttemptStatus), default=AttemptStatus.IN_PROGRESS, index=True
    )
    question_order: Mapped[list[Any] | None] = mapped_column(JSON)  # per-student shuffle
    option_order: Mapped[dict[str, list[int]] | None] = mapped_column(JSON)  # question id -> ids
    submit_reason: Mapped[SubmitReason | None] = mapped_column(str_enum(SubmitReason))
    # Set once every answer is graded (status EVALUATED); None while marks are pending.
    score: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    correct_count: Mapped[int | None] = mapped_column(SmallInteger)
    wrong_count: Mapped[int | None] = mapped_column(SmallInteger)
    unanswered_count: Mapped[int | None] = mapped_column(SmallInteger)
    tab_switch_count: Mapped[int] = mapped_column(SmallInteger, default=0)

    answers: Mapped[list["ExamAnswer"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ExamAnswer.id"
    )


class ExamAnswer(IdMixin, TimestampMixin, Base):
    """Spec table 11. Auto-saved on every change during the attempt."""

    __tablename__ = "exam_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id", name="uq_exam_answers_pair"),)

    attempt_id: Mapped[int] = fk("exam_attempts.id", ondelete="CASCADE")
    question_id: Mapped[int] = fk("questions.id")
    selected_option_ids: Mapped[list[int] | None] = mapped_column(JSON)
    text_answer: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(String(500))
    file_name: Mapped[str | None] = mapped_column(String(255))
    marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    # None = waiting for the teacher (short, long and file answers); negative with negative marking.
    marks_awarded: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    teacher_comment: Mapped[str | None] = mapped_column(Text)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime)
