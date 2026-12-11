from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.notifications.service import notify
from app.modules.reviews.models import Review
from app.modules.reviews.schemas import ReviewCreate
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User


def create_review(db: Session, student: User, data: ReviewCreate) -> Review:
    """Allowed only after the booking is Completed, and only once per booking (Section 5)."""
    booking = db.get(Booking, data.booking_id)
    if booking is None or booking.student_id != student.id:
        raise NotFound("Booking not found")
    if booking.status != BookingStatus.COMPLETED:
        raise RuleViolation("You can review a tuition only after it is completed")
    if booking.review is not None:
        raise Conflict("You have already reviewed this booking", code="already_reviewed")

    review = Review(
        booking=booking,
        student_id=student.id,
        teacher_profile_id=booking.teacher_profile_id,
        rating=data.rating,
        comment=data.comment,
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError:  # a second request raced past the check above
        db.rollback()
        raise Conflict("You have already reviewed this booking", code="already_reviewed") from None

    _refresh_teacher_rating(db, booking.teacher_profile_id)
    notify(
        db,
        booking.teacher_profile.user_id,
        "New review",
        f"{student.name} rated your {booking.subject} tuition {data.rating}/5.",
    )
    db.commit()
    return review


def list_for_teacher(db: Session, teacher_id: int, params: PageParams) -> tuple[list[Review], int]:
    stmt = select(Review).where(Review.teacher_profile_id == teacher_id).order_by(Review.id.desc())
    return paginate(db, stmt, params)


def _refresh_teacher_rating(db: Session, teacher_profile_id: int) -> None:
    average, count = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(
            Review.teacher_profile_id == teacher_profile_id
        )
    ).one()
    profile = db.get(TeacherProfile, teacher_profile_id)
    if profile is not None:
        profile.rating_avg = Decimal(str(round(float(average or 0), 2)))
        profile.rating_count = count
