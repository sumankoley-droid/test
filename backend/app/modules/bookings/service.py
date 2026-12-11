"""Booking workflow (Sections 4 and 5).

Status flow:  pending -> accepted | rejected | cancelled
              accepted -> completed | cancelled
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import local_today, utcnow
from app.core.exceptions import Conflict, NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.modules.bookings.models import (
    ACTIVE_BOOKING_STATUSES,
    CONTACT_VISIBLE_STATUSES,
    Booking,
    BookingStatus,
    FeePlan,
)
from app.modules.bookings.schemas import BookingCreate, BookingRead, ContactInfo, FeeOptions
from app.modules.notifications.service import notify
from app.modules.payments import service as payments_service
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile, TeachingMode
from app.modules.users.models import User, UserRole

_ALLOWED_MOVES: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.PENDING: {
        BookingStatus.ACCEPTED,
        BookingStatus.REJECTED,
        BookingStatus.CANCELLED,
    },
    BookingStatus.ACCEPTED: {BookingStatus.COMPLETED, BookingStatus.CANCELLED},
}


def _move(booking: Booking, to: BookingStatus) -> None:
    if to not in _ALLOWED_MOVES.get(booking.status, set()):
        raise RuleViolation(
            f"A {booking.status.value} booking cannot be {to.value}", code="invalid_status"
        )
    booking.status = to


def to_read(booking: Booking, viewer: User) -> BookingRead:
    contact = None
    if booking.status in CONTACT_VISIBLE_STATUSES and viewer.role != UserRole.ADMIN:
        other = booking.teacher_profile.user if viewer.id == booking.student_id else booking.student
        contact = ContactInfo(name=other.name, email=other.email, phone=other.phone)
    return BookingRead(
        id=booking.id,
        status=booking.status,
        subject=booking.subject,
        class_level=booking.class_level,
        mode=booking.mode,
        preferred_days=booking.preferred_days,
        preferred_time=booking.preferred_time,
        start_date=booking.start_date,
        message=booking.message,
        teacher_note=booking.teacher_note,
        fee_plan=booking.fee_plan,
        fee_amount=booking.fee_amount,
        fee_options=FeeOptions(
            monthly=booking.teacher_profile.monthly_fee,
            one_time=booking.teacher_profile.one_time_fee,
            per_class=booking.teacher_profile.per_class_fee,
        ),
        teacher_id=booking.teacher_profile_id,
        teacher_name=booking.teacher_profile.name,
        student_id=booking.student_id,
        student_name=booking.student.name,
        contact=contact,
        has_review=booking.review is not None,
        created_at=booking.created_at,
        responded_at=booking.responded_at,
        completed_at=booking.completed_at,
        cancelled_at=booking.cancelled_at,
        cancel_reason=booking.cancel_reason,
    )


# --- Student ---


def create_booking(db: Session, student: User, data: BookingCreate) -> Booking:
    teacher = teachers_service.get_bookable_teacher(db, data.teacher_id)

    if data.start_date < local_today():
        raise RuleViolation("The start date cannot be in the past")
    if teacher.mode != TeachingMode.BOTH and teacher.mode != data.mode.value:
        raise RuleViolation(f"This teacher teaches {teacher.mode} only")
    if data.subject.lower() not in {s.lower() for s in teacher.subject_names}:
        raise RuleViolation("This teacher does not teach that subject")

    duplicate = db.scalar(
        select(Booking.id)
        .where(
            Booking.student_id == student.id,
            Booking.teacher_profile_id == teacher.id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
        )
        .limit(1)
    )
    if duplicate:
        raise Conflict(
            "You already have an active booking with this teacher", code="duplicate_booking"
        )

    booking = Booking(
        student_id=student.id,
        teacher_profile_id=teacher.id,
        **data.model_dump(exclude={"teacher_id"}),
    )
    db.add(booking)
    notify(
        db,
        teacher.user_id,
        "New booking request",
        f"{student.name} wants {data.subject} tuition from {data.start_date:%d %b %Y}.",
        link="/teacher/bookings",
    )
    db.commit()
    return booking


def cancel_by_student(db: Session, student: User, booking_id: int, reason: str | None) -> Booking:
    booking = _get_owned(db, booking_id, student_id=student.id)
    _cancel(booking, by=student, reason=reason)
    notify(
        db,
        booking.teacher_profile.user_id,
        "Booking cancelled",
        f"{student.name} cancelled the {booking.subject} booking.",
        link="/teacher/bookings",
    )
    db.commit()
    return booking


# --- Teacher ---


_PLAN_LABELS = {
    FeePlan.MONTHLY: "monthly",
    FeePlan.ONE_TIME: "one-time",
    FeePlan.PER_CLASS: "per-class",
}


def accept(
    db: Session,
    teacher_user: User,
    booking_id: int,
    note: str | None,
    fee_plan: FeePlan = FeePlan.MONTHLY,
) -> Booking:
    booking = _get_for_teacher(db, teacher_user, booking_id)
    profile = booking.teacher_profile
    # Section 16.2: the fee of the chosen plan is attached to the booking when it is accepted.
    fee = {
        FeePlan.MONTHLY: profile.monthly_fee,
        FeePlan.ONE_TIME: profile.one_time_fee,
        FeePlan.PER_CLASS: profile.per_class_fee,
    }[fee_plan]
    if fee is None:
        raise RuleViolation(
            f"Add a {_PLAN_LABELS[fee_plan]} fee to your profile before choosing that plan",
            code="fee_not_set",
        )
    _move(booking, BookingStatus.ACCEPTED)
    booking.teacher_note = note
    booking.responded_at = utcnow()
    booking.fee_plan = fee_plan
    booking.fee_amount = fee
    notify(
        db,
        booking.student_id,
        "Booking accepted",
        f"{booking.teacher_profile.name} accepted your {booking.subject} booking. "
        "Contact details are now visible.",
        link="/student/bookings",
    )
    payments_service.on_booking_accepted(db, booking)  # a one-time fee is due at once
    db.commit()
    return booking


def reject(db: Session, teacher_user: User, booking_id: int, note: str | None) -> Booking:
    booking = _get_for_teacher(db, teacher_user, booking_id)
    _move(booking, BookingStatus.REJECTED)
    booking.teacher_note = note
    booking.responded_at = utcnow()
    notify(
        db,
        booking.student_id,
        "Booking not accepted",
        f"{booking.teacher_profile.name} could not take your {booking.subject} booking.",
        link="/student/bookings",
    )
    db.commit()
    return booking


def complete(db: Session, teacher_user: User, booking_id: int) -> Booking:
    booking = _get_for_teacher(db, teacher_user, booking_id)
    _move(booking, BookingStatus.COMPLETED)
    booking.completed_at = utcnow()
    notify(
        db,
        booking.student_id,
        "Tuition completed",
        f"Your {booking.subject} tuition with {booking.teacher_profile.name} is complete. "
        "You can now rate it.",
        link="/student/bookings",
    )
    # Imported here: the certificates module reads bookings, so a top-level import would cycle.
    from app.modules.certificates.hooks import on_booking_completed

    on_booking_completed(db, booking)  # Course Completion Certificate (Section 15.2)
    db.commit()
    return booking


# --- Admin ---


def cancel_by_admin(db: Session, admin: User, booking_id: int, reason: str | None) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    _cancel(booking, by=admin, reason=reason or "Cancelled by the admin")
    for user_id in (booking.student_id, booking.teacher_profile.user_id):
        notify(
            db,
            user_id,
            "Booking cancelled",
            f"The {booking.subject} booking was cancelled by the admin.",
        )
    db.commit()
    return booking


def cancel_pending_for_teacher(db: Session, profile: TeacherProfile, by: User, reason: str) -> int:
    """Cancel a teacher's pending requests (used on suspension). Does not commit."""
    pending = db.scalars(
        select(Booking).where(
            Booking.teacher_profile_id == profile.id, Booking.status == BookingStatus.PENDING
        )
    ).all()
    for booking in pending:
        _cancel(booking, by=by, reason=reason)
        notify(
            db,
            booking.student_id,
            "Booking cancelled",
            f"Your {booking.subject} request was cancelled because the teacher is unavailable.",
            link="/student/bookings",
        )
    return len(pending)


# --- Queries ---


def student_ids_for_teacher(
    db: Session,
    teacher_profile_id: int,
    statuses: tuple[BookingStatus, ...] = CONTACT_VISIBLE_STATUSES,
) -> set[int]:
    """IDs of students with a booking in `statuses` with this teacher (default: accepted or
    completed). Used to decide who a teacher may assign tests to or invite to classes."""
    stmt = select(Booking.student_id).where(
        Booking.teacher_profile_id == teacher_profile_id, Booking.status.in_(statuses)
    )
    return set(db.scalars(stmt))


def students_for_teacher(
    db: Session,
    teacher_profile_id: int,
    statuses: tuple[BookingStatus, ...] = CONTACT_VISIBLE_STATUSES,
) -> list[tuple[User, Booking]]:
    """Each student with their most recent booking in `statuses` with this teacher."""
    stmt = (
        select(Booking)
        .where(Booking.teacher_profile_id == teacher_profile_id, Booking.status.in_(statuses))
        .order_by(Booking.id.desc())
    )
    latest: dict[int, Booking] = {}
    for booking in db.scalars(stmt):
        latest.setdefault(booking.student_id, booking)
    return sorted(((b.student, b) for b in latest.values()), key=lambda pair: pair[0].name.lower())


def list_for_user(
    db: Session, user: User, params: PageParams, status: BookingStatus | None = None
) -> tuple[list[Booking], int]:
    stmt = select(Booking)
    if user.role == UserRole.STUDENT:
        stmt = stmt.where(Booking.student_id == user.id)
    elif user.role == UserRole.TEACHER:
        profile = teachers_service.get_profile_for_user(db, user)
        stmt = stmt.where(Booking.teacher_profile_id == profile.id)
    if status:
        stmt = stmt.where(Booking.status == status)
    return paginate(db, stmt.order_by(Booking.id.desc()), params)


def get_for_viewer(db: Session, viewer: User, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    is_party = viewer.id in (booking.student_id, booking.teacher_profile.user_id)
    if not is_party and viewer.role != UserRole.ADMIN:
        raise NotFound("Booking not found")
    return booking


# --- Helpers ---


def _cancel(booking: Booking, *, by: User, reason: str | None) -> None:
    _move(booking, BookingStatus.CANCELLED)
    booking.cancelled_at = utcnow()
    booking.cancelled_by_id = by.id
    booking.cancel_reason = reason


def _get_owned(db: Session, booking_id: int, *, student_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None or booking.student_id != student_id:
        raise NotFound("Booking not found")
    return booking


def _get_for_teacher(db: Session, teacher_user: User, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None or booking.teacher_profile.user_id != teacher_user.id:
        raise NotFound("Booking not found")
    return booking
