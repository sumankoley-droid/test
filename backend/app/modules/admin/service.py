"""Admin workflows. Teacher verification lives here because it spans teachers, bookings and
notifications (Section 3)."""

from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.exceptions import NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.core.storage import resolve_private_file
from app.modules.admin.schemas import DashboardStats
from app.modules.bookings import service as bookings_service
from app.modules.bookings.models import ACTIVE_BOOKING_STATUSES, Booking, BookingStatus
from app.modules.notifications.service import notify
from app.modules.teachers.models import TeacherProfile, TeacherStatus
from app.modules.users.models import User, UserRole


def dashboard_stats(db: Session) -> DashboardStats:
    def teachers_with(status: TeacherStatus) -> int:
        stmt = select(func.count(TeacherProfile.id)).where(TeacherProfile.status == status)
        return db.scalar(stmt) or 0

    students = select(func.count(User.id)).where(User.role == UserRole.STUDENT)
    active = select(func.count(Booking.id)).where(Booking.status.in_(ACTIVE_BOOKING_STATUSES))
    return DashboardStats(
        pending_teachers=teachers_with(TeacherStatus.PENDING),
        approved_teachers=teachers_with(TeacherStatus.APPROVED),
        students=db.scalar(students) or 0,
        active_bookings=db.scalar(active) or 0,
        total_bookings=db.scalar(select(func.count(Booking.id))) or 0,
    )


# --- Teacher verification ---


def list_teachers(
    db: Session, params: PageParams, status: TeacherStatus | None = None, q: str | None = None
) -> tuple[list[TeacherProfile], int]:
    stmt = select(TeacherProfile).join(TeacherProfile.user)
    if status:
        stmt = stmt.where(TeacherProfile.status == status)
    if q:
        term = q.strip()
        stmt = stmt.where(
            or_(
                User.name.contains(term, autoescape=True),
                User.email.contains(term, autoescape=True),
            )
        )
    # Oldest pending first, so the queue is worked in order.
    return paginate(db, stmt.order_by(TeacherProfile.id.asc()), params)


def get_teacher(db: Session, teacher_id: int) -> TeacherProfile:
    profile = db.get(TeacherProfile, teacher_id)
    if profile is None:
        raise NotFound("Teacher not found")
    return profile


def teacher_document_path(db: Session, teacher_id: int, document_id: int) -> tuple[Path, str]:
    profile = get_teacher(db, teacher_id)
    document = next((d for d in profile.documents if d.id == document_id), None)
    if document is None:
        raise NotFound("Document not found")
    return resolve_private_file(document.stored_path), document.original_name


def approve_teacher(db: Session, teacher_id: int) -> TeacherProfile:
    profile = _require_status(get_teacher(db, teacher_id), TeacherStatus.PENDING, "approved")
    if not profile.is_profile_complete:
        raise RuleViolation("The teacher has not completed their profile yet")
    profile.status = TeacherStatus.APPROVED
    profile.admin_note = None
    profile.reviewed_at = utcnow()
    notify(
        db,
        profile.user_id,
        "Profile approved",
        "Your tutor profile is live. Students can now find and book you.",
        link="/teacher",
    )
    db.commit()
    return profile


def reject_teacher(db: Session, teacher_id: int, reason: str) -> TeacherProfile:
    profile = _require_status(get_teacher(db, teacher_id), TeacherStatus.PENDING, "rejected")
    profile.status = TeacherStatus.REJECTED
    profile.admin_note = reason
    profile.reviewed_at = utcnow()
    notify(
        db,
        profile.user_id,
        "Profile needs changes",
        f"Your profile was not approved: {reason} Edit your profile to resubmit it.",
        link="/teacher/profile",
    )
    db.commit()
    return profile


def suspend_teacher(db: Session, admin: User, teacher_id: int, reason: str) -> TeacherProfile:
    """Hides the profile, blocks login and cancels pending requests (Section 3)."""
    profile = _require_status(get_teacher(db, teacher_id), TeacherStatus.APPROVED, "suspended")
    profile.status = TeacherStatus.SUSPENDED
    profile.admin_note = reason
    profile.reviewed_at = utcnow()
    profile.user.is_active = False
    bookings_service.cancel_pending_for_teacher(db, profile, by=admin, reason="Teacher suspended")
    # The teacher can no longer log in, so the email/SMS copy is what reaches them (Section 9).
    notify(
        db,
        profile.user_id,
        "Profile suspended",
        f"Your tutor profile has been suspended: {reason} Contact support to resolve it.",
        sms=True,
    )
    db.commit()
    return profile


def reinstate_teacher(db: Session, teacher_id: int) -> TeacherProfile:
    profile = _require_status(get_teacher(db, teacher_id), TeacherStatus.SUSPENDED, "reinstated")
    profile.status = TeacherStatus.APPROVED
    profile.admin_note = None
    profile.reviewed_at = utcnow()
    profile.user.is_active = True
    notify(
        db,
        profile.user_id,
        "Profile reinstated",
        "Your tutor profile is live again.",
        link="/teacher",
    )
    db.commit()
    return profile


# --- Students ---


def list_students(
    db: Session, params: PageParams, q: str | None = None, blocked: bool | None = None
) -> tuple[list[User], int]:
    stmt = select(User).where(User.role == UserRole.STUDENT)
    if q:
        term = q.strip()
        stmt = stmt.where(
            or_(
                User.name.contains(term, autoescape=True),
                User.email.contains(term, autoescape=True),
            )
        )
    if blocked is not None:
        stmt = stmt.where(User.is_active.is_(not blocked))
    return paginate(db, stmt.order_by(User.id.desc()), params)


def set_student_blocked(db: Session, student_id: int, blocked: bool) -> User:
    student = db.get(User, student_id)
    if student is None or student.role != UserRole.STUDENT:
        raise NotFound("Student not found")
    student.is_active = not blocked
    db.commit()
    return student


# --- Bookings ---


def list_bookings(
    db: Session, params: PageParams, status: BookingStatus | None = None
) -> tuple[list[Booking], int]:
    stmt = select(Booking)
    if status:
        stmt = stmt.where(Booking.status == status)
    return paginate(db, stmt.order_by(Booking.id.desc()), params)


def _require_status(
    profile: TeacherProfile, expected: TeacherStatus, action: str
) -> TeacherProfile:
    if profile.status != expected:
        raise RuleViolation(
            f"Only a {expected.value} teacher can be {action} (this one is {profile.status.value})",
            code="invalid_status",
        )
    return profile
