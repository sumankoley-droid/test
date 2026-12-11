from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    DateTime,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, Money, TimestampMixin, fk, str_enum

if TYPE_CHECKING:
    from app.modules.users.models import User


class TeacherStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class TeachingMode(StrEnum):
    ONLINE = "online"
    OFFLINE = "offline"
    BOTH = "both"


class DocumentKind(StrEnum):
    CERTIFICATE = "certificate"
    ID_PROOF = "id_proof"
    OTHER = "other"


class TeacherProfile(IdMixin, TimestampMixin, Base):
    """Spec table 2. Hidden from students until an admin approves it (Section 3)."""

    __tablename__ = "teacher_profiles"

    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE", unique=True)
    qualification: Mapped[str | None] = mapped_column(String(255))
    experience_years: Mapped[int | None] = mapped_column(SmallInteger)
    monthly_fee: Mapped[Decimal | None] = mapped_column(Money)
    # Optional fee plans (Section 16.2); the teacher picks one per booking when accepting it.
    one_time_fee: Mapped[Decimal | None] = mapped_column(Money)  # a short course, billed once
    per_class_fee: Mapped[Decimal | None] = mapped_column(Money)  # billed for classes attended
    mode: Mapped[TeachingMode | None] = mapped_column(str_enum(TeachingMode))
    city: Mapped[str | None] = mapped_column(String(100), index=True)
    area: Mapped[str | None] = mapped_column(String(100))
    bio: Mapped[str | None] = mapped_column(Text)
    classes: Mapped[list[str]] = mapped_column(JSON, default=list)  # classes or boards
    signature_path: Mapped[str | None] = mapped_column(String(500))  # for certificates

    status: Mapped[TeacherStatus] = mapped_column(
        str_enum(TeacherStatus), default=TeacherStatus.PENDING, index=True
    )
    admin_note: Mapped[str | None] = mapped_column(Text)  # rejection or suspension reason
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Kept in step with the reviews table, so search can sort by rating cheaply.
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0"))
    rating_count: Mapped[int] = mapped_column(Integer, default=0)

    user: Mapped["User"] = relationship(back_populates="teacher_profile", lazy="selectin")
    subjects: Mapped[list["TeacherSubject"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="TeacherSubject.subject"
    )
    documents: Mapped[list["TeacherDocument"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="TeacherDocument.id"
    )

    @property
    def name(self) -> str:
        return self.user.name

    @property
    def subject_names(self) -> list[str]:
        return [s.subject for s in self.subjects]

    @property
    def is_profile_complete(self) -> bool:
        return bool(
            self.subjects
            and self.qualification
            and self.monthly_fee is not None
            and self.mode
            and self.city
        )


class TeacherSubject(IdMixin, Base):
    """One row per subject a teacher teaches, so search by subject uses an index."""

    __tablename__ = "teacher_subjects"
    __table_args__ = (
        UniqueConstraint(
            "teacher_profile_id", "subject", name="uq_teacher_subjects_teacher_subject"
        ),
    )

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", ondelete="CASCADE")
    subject: Mapped[str] = mapped_column(String(100), index=True)


class TeacherDocument(IdMixin, TimestampMixin, Base):
    """Certificates and ID proof uploaded for verification. Stored privately (app.core.storage)."""

    __tablename__ = "teacher_documents"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", ondelete="CASCADE")
    kind: Mapped[DocumentKind] = mapped_column(str_enum(DocumentKind))
    original_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
