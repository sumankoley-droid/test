from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, fk

if TYPE_CHECKING:
    from app.modules.bookings.models import Booking
    from app.modules.users.models import User


class Review(IdMixin, TimestampMixin, Base):
    """Spec table 4. One review per completed booking (unique booking_id enforces it)."""

    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),)

    booking_id: Mapped[int] = fk("bookings.id", ondelete="CASCADE", unique=True)
    student_id: Mapped[int] = fk("users.id")
    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)

    booking: Mapped["Booking"] = relationship(back_populates="review")
    student: Mapped["User"] = relationship(lazy="selectin")

    @property
    def student_name(self) -> str:
        return self.student.name
