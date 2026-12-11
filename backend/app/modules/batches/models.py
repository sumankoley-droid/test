from typing import TYPE_CHECKING

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, fk

if TYPE_CHECKING:
    from app.modules.users.models import User


class StudentBatch(IdMixin, TimestampMixin, Base):
    """A teacher's named group of students, used to assign tests and invite to classes."""

    __tablename__ = "student_batches"
    __table_args__ = (
        UniqueConstraint("teacher_profile_id", "name", name="uq_student_batches_teacher_name"),
    )

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", ondelete="CASCADE")
    name: Mapped[str] = mapped_column(String(100))

    members: Mapped[list["StudentBatchMember"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="StudentBatchMember.id"
    )


class StudentBatchMember(IdMixin, Base):
    __tablename__ = "student_batch_members"
    __table_args__ = (
        UniqueConstraint("batch_id", "student_id", name="uq_student_batch_members_pair"),
    )

    batch_id: Mapped[int] = fk("student_batches.id", ondelete="CASCADE")
    student_id: Mapped[int] = fk("users.id", ondelete="CASCADE")

    student: Mapped["User"] = relationship(lazy="selectin")
