"""Attendance (Section 17): marking by Join, QR code or Meet/Zoom report, teacher and admin
corrections, leave, reports and low-attendance alerts.

Attendance % = (present + late) / (classes held - excused), over completed classes the
student was invited to. A held class with no record counts as absent.
"""

import re
import secrets
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import segno
from fastapi.responses import Response
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.excel import xlsx_response
from app.core.exceptions import Conflict, NotFound, PermissionDenied, RuleViolation
from app.core.pagination import PageParams, paginate
from app.modules.admin.platform_settings import get_setting
from app.modules.attendance.models import (
    ATTENDED_STATUSES,
    AttendanceAlert,
    AttendanceChange,
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
    LeaveRequest,
    LeaveStatus,
)
from app.modules.attendance.schemas import (
    AdminOverview,
    AdminTeacherRow,
    AttendanceChangeRead,
    AttendanceSheet,
    AttendanceSummary,
    CalendarEntry,
    ClassAttendanceRow,
    ImportResult,
    LeaveCreate,
    LeaveRead,
    MarkRequest,
    MonthAttendance,
    QrCodeRead,
    ScanResult,
    SheetEntry,
    StudentAttendanceRow,
    StudentReport,
    TeacherAttendanceRow,
)
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.service import student_ids_for_teacher
from app.modules.classes import service as classes_service
from app.modules.classes.models import ClassInvitee, ClassStatus, LiveClass
from app.modules.classes.schemas import JoinInfo
from app.modules.integrations import meetings
from app.modules.notifications.service import notify, notify_parent
from app.modules.payments import access as payments_access
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole

QR_PURPOSE = "class-attendance"
QR_LIFETIME = timedelta(minutes=5)  # the teacher's page shows a fresh code every minute
MIN_CLASSES_FOR_ALERT = 3  # no low-attendance alert after a single missed class
MAX_ADMIN_STUDENT_ROWS = 500
MONTHS_SHOWN = 12


# --- Settings ---


def _late_after(db: Session) -> timedelta:
    return timedelta(minutes=int(get_setting(db, "attendance.late_after_minutes")))


def _minimum_percent(db: Session) -> float:
    return float(get_setting(db, "attendance.minimum_percent"))


def _arrival_status(db: Session, cls: LiveClass, at: datetime) -> AttendanceStatus:
    """Present, or Late when joining more than N minutes after the start (Section 17.3)."""
    return (
        AttendanceStatus.LATE if at > cls.starts_at + _late_after(db) else AttendanceStatus.PRESENT
    )


# --- Recording a status (every change is logged) ---


def _record(db: Session, class_id: int, student_id: int) -> AttendanceRecord | None:
    return db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.class_id == class_id, AttendanceRecord.student_id == student_id
        )
    )


def _apply(
    db: Session,
    class_id: int,
    student_id: int,
    status: AttendanceStatus,
    source: AttendanceSource,
    *,
    actor_id: int | None,
    join_time: datetime | None = None,
    note: str | None = None,
) -> AttendanceRecord:
    """Create or change a student's attendance for a class, and log the change."""
    now = clock.utcnow()
    record = _record(db, class_id, student_id)
    staff_sources = (AttendanceSource.TEACHER, AttendanceSource.ADMIN, AttendanceSource.IMPORT)
    if record is None:
        record = AttendanceRecord(
            class_id=class_id,
            student_id=student_id,
            status=status,
            source=source,
            join_time=join_time,
            marked_by_id=actor_id if source in staff_sources else None,
        )
        db.add(record)
        db.flush()
        old_status = None
    else:
        old_status = record.status
        if join_time is not None and record.join_time is None:
            record.join_time = join_time
        if old_status == status:
            return record
        record.status = status
        record.source = source
        if source in (*staff_sources, AttendanceSource.LEAVE):
            record.edited_by_id = actor_id
            record.edited_at = now
    db.add(
        AttendanceChange(
            record_id=record.id,
            old_status=old_status,
            new_status=status,
            source=source,
            changed_by_id=actor_id,
            changed_at=now,
            note=note,
        )
    )
    return record


# --- Students: Join and QR code ---


def _check_can_attend(db: Session, cls: LiveClass, student: User, now: datetime) -> None:
    if classes_service.display_status(cls, now) == ClassStatus.CANCELLED:
        raise RuleViolation("This class was cancelled", code="class_cancelled")
    opens_at, closes_at = classes_service.join_window(cls, classes_service.join_opens_minutes(db))
    if now < opens_at:
        raise RuleViolation(
            f"You can join from {classes_service.format_when(opens_at)}", code="join_not_open"
        )
    if now >= closes_at:
        raise RuleViolation("This class has ended", code="class_ended")
    if payments_access.is_blocked_for_overdue(db, student.id):
        raise PermissionDenied(
            "Your fees are overdue. Please pay them to join classes.", code="fees_overdue"
        )


def _mark_arrival(
    db: Session, cls: LiveClass, student: User, source: AttendanceSource, now: datetime
) -> AttendanceRecord:
    """First arrival counts. A teacher's Absent, or Excused leave, is replaced by the arrival."""
    record = _record(db, cls.id, student.id)
    if record is not None and record.status in ATTENDED_STATUSES:
        return record
    note = (
        "Joined from TutorNest" if source == AttendanceSource.JOIN else "Scanned the class QR code"
    )
    return _apply(
        db,
        cls.id,
        student.id,
        _arrival_status(db, cls, now),
        source,
        actor_id=student.id,
        join_time=now,
        note=note,
    )


def join_class(db: Session, student: User, class_id: int) -> JoinInfo:
    """Join (Section 14.4): only invitees, only inside the join window; records attendance."""
    cls = classes_service.get_class_for_viewer(db, student, class_id)
    now = clock.utcnow()
    _check_can_attend(db, cls, student, now)
    record = _mark_arrival(db, cls, student, AttendanceSource.JOIN, now)
    db.commit()
    return JoinInfo(
        meeting_url=cls.meeting_url,
        meeting_id=cls.meeting_id,
        passcode=cls.passcode,
        attendance_status=record.status,
    )


def _qr_key() -> str:
    # Separate from the login-token key, so neither kind of token works as the other.
    return f"{settings.jwt_secret}:{QR_PURPOSE}"


def make_qr(db: Session, teacher: User, class_id: int) -> QrCodeRead:
    """A short-lived QR code for the teacher to show in class (Section 17.2)."""
    cls = classes_service.get_class_for_teacher(db, teacher, class_id)
    now = clock.utcnow()
    opens_at, closes_at = classes_service.join_window(cls, classes_service.join_opens_minutes(db))
    if cls.status == ClassStatus.CANCELLED or not (opens_at <= now < closes_at):
        raise RuleViolation(
            "The QR code works from the time students can join until the class ends",
            code="qr_not_available",
        )
    expires = datetime.now(UTC) + QR_LIFETIME
    token = jwt.encode(
        {"purpose": QR_PURPOSE, "cid": cls.id, "exp": expires, "n": secrets.token_hex(4)},
        _qr_key(),
        algorithm=settings.jwt_algorithm,
    )
    url = f"{settings.public_app_url}/student/attendance/scan/{token}"
    return QrCodeRead(
        data_uri=segno.make(url, error="m").svg_data_uri(scale=6, border=2),
        url=url,
        expires_at=expires.replace(tzinfo=None),
    )


def scan_qr(db: Session, student: User, token: str) -> ScanResult:
    try:
        claims = jwt.decode(
            token,
            _qr_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "cid", "purpose"]},
        )
    except jwt.ExpiredSignatureError:
        raise RuleViolation(
            "This QR code has expired. Scan the code on the screen again.", code="qr_expired"
        ) from None
    except jwt.PyJWTError:
        raise RuleViolation("This QR code is not valid", code="qr_invalid") from None
    if claims.get("purpose") != QR_PURPOSE:
        raise RuleViolation("This QR code is not valid", code="qr_invalid")

    cls = db.get(LiveClass, int(claims["cid"]))
    if cls is None or not classes_service.is_invited(cls, student.id):
        raise PermissionDenied("You are not invited to this class", code="not_invited")
    now = clock.utcnow()
    _check_can_attend(db, cls, student, now)
    record = _mark_arrival(db, cls, student, AttendanceSource.QR, now)
    db.commit()
    return ScanResult(class_id=cls.id, class_title=cls.title, status=record.status)


# --- Teachers and admins: the attendance sheet ---


def _staff_class(db: Session, user: User, class_id: int) -> LiveClass:
    if user.role == UserRole.ADMIN:
        cls = db.get(LiveClass, class_id)
        if cls is None:
            raise NotFound("Class not found")
        return cls
    if user.role == UserRole.TEACHER:
        return classes_service.get_class_for_teacher(db, user, class_id)
    raise PermissionDenied("You do not have access to this page")


def _edit_state(
    db: Session, cls: LiveClass, user: User, now: datetime
) -> tuple[bool, datetime | None]:
    """Teachers can edit from the start of class until N hours after it ends (Section 17.6);
    after that only the admin can."""
    deadline = cls.ends_at + timedelta(hours=int(get_setting(db, "attendance.teacher_edit_hours")))
    started = cls.status != ClassStatus.CANCELLED and now >= cls.starts_at
    if user.role == UserRole.ADMIN:
        return started, None
    return started and now <= deadline, deadline


def _summary(held: int, present: int, late: int, excused: int) -> AttendanceSummary:
    held, present, late, excused = (int(v or 0) for v in (held, present, late, excused))
    counted = held - excused
    return AttendanceSummary(
        held=held,
        present=present,
        late=late,
        absent=max(counted - present - late, 0),
        excused=excused,
        percent=round((present + late) * 100 / counted, 1) if counted > 0 else None,
    )


def _sheet(db: Session, cls: LiveClass, user: User, now: datetime) -> AttendanceSheet:
    records = {
        r.student_id: r
        for r in db.scalars(select(AttendanceRecord).where(AttendanceRecord.class_id == cls.id))
    }
    entries = []
    for invitee in sorted(cls.invitees, key=lambda i: i.student.name.lower()):
        record = records.get(invitee.student_id)
        entries.append(
            SheetEntry(
                student_id=invitee.student_id,
                name=invitee.student.name,
                email=invitee.student.email,
                status=record.status if record else None,
                source=record.source if record else None,
                join_time=record.join_time if record else None,
                edited_at=record.edited_at if record else None,
            )
        )
    status = classes_service.display_status(cls, now)
    statuses = [e.status for e in entries]
    # Once the class is over, unmarked students count as absent; before that, only the marked.
    held = (
        len(statuses) if status == ClassStatus.COMPLETED else sum(s is not None for s in statuses)
    )
    can_edit, deadline = _edit_state(db, cls, user, now)
    return AttendanceSheet(
        class_id=cls.id,
        title=cls.title,
        subject=cls.subject,
        starts_at=cls.starts_at,
        ends_at=cls.ends_at,
        status=status,
        can_edit=can_edit,
        edit_deadline=deadline,
        has_provider_report=bool(cls.provider_ref),
        entries=entries,
        summary=_summary(
            held,
            statuses.count(AttendanceStatus.PRESENT),
            statuses.count(AttendanceStatus.LATE),
            statuses.count(AttendanceStatus.EXCUSED),
        ),
    )


def sheet(db: Session, user: User, class_id: int) -> AttendanceSheet:
    return _sheet(db, _staff_class(db, user, class_id), user, clock.utcnow())


def mark(db: Session, user: User, class_id: int, data: MarkRequest) -> AttendanceSheet:
    """The teacher reviews and corrects the list (Present, Late, Absent, Excused)."""
    cls = _staff_class(db, user, class_id)
    now = clock.utcnow()
    if cls.status == ClassStatus.CANCELLED:
        raise RuleViolation("This class was cancelled", code="class_cancelled")
    if now < cls.starts_at:
        raise RuleViolation(
            "Attendance can be marked once the class starts", code="class_not_started"
        )
    can_edit, deadline = _edit_state(db, cls, user, now)
    if not can_edit:
        raise PermissionDenied(
            f"Attendance could be changed until {classes_service.format_when(deadline)}. "
            "Ask the admin to correct it now.",
            code="edit_window_closed",
        )
    invited = {i.student_id for i in cls.invitees}
    if any(entry.student_id not in invited for entry in data.entries):
        raise RuleViolation("Some students are not invited to this class", code="not_invited")
    source = AttendanceSource.ADMIN if user.role == UserRole.ADMIN else AttendanceSource.TEACHER
    for entry in data.entries:
        _apply(db, cls.id, entry.student_id, entry.status, source, actor_id=user.id)
    db.commit()
    return _sheet(db, cls, user, now)


def changes(db: Session, user: User, class_id: int) -> list[AttendanceChangeRead]:
    cls = _staff_class(db, user, class_id)
    rows = db.scalars(
        select(AttendanceChange)
        .join(AttendanceRecord, AttendanceRecord.id == AttendanceChange.record_id)
        .where(AttendanceRecord.class_id == cls.id)
        .order_by(AttendanceChange.id.desc())
    ).all()
    return [
        AttendanceChangeRead(
            id=change.id,
            student_id=change.record.student_id,
            student_name=change.record.student.name,
            old_status=change.old_status,
            new_status=change.new_status,
            source=change.source,
            changed_by_name=change.changed_by.name if change.changed_by else None,
            changed_at=change.changed_at,
            note=change.note,
        )
        for change in rows
    ]


def import_from_platform(db: Session, user: User, class_id: int) -> ImportResult:
    """Read the Meet/Zoom participant report and mark matching invitees (Section 17.2)."""
    cls = _staff_class(db, user, class_id)
    now = clock.utcnow()
    if not cls.provider_ref:
        raise RuleViolation(
            "This class's link was not created automatically, so there is no Meet or Zoom "
            "report to import",
            code="no_provider_report",
        )
    can_edit, _ = _edit_state(db, cls, user, now)
    if not can_edit:
        raise PermissionDenied(
            "Attendance can be imported from the start of class until the editing window closes",
            code="edit_window_closed",
        )
    participants = meetings.fetch_participants(
        db, cls.teacher_profile_id, cls.platform, cls.provider_ref
    )

    # A shared series link reports every session: count only joins during this class.
    window_start, window_end = classes_service.join_window(
        cls, classes_service.join_opens_minutes(db)
    )
    invitees = [i.student for i in cls.invitees]
    by_email = {u.email.lower(): u for u in invitees}
    by_name = {u.name.strip().lower(): u for u in invitees}
    first_join: dict[int, datetime] = {}
    unmatched: set[str] = set()
    for participant in participants:
        if not (window_start <= participant.joined_at <= window_end):
            continue
        student = by_email.get((participant.email or "").lower()) or by_name.get(
            participant.name.strip().lower()
        )
        if student is None:
            unmatched.add(participant.name)
            continue
        current = first_join.get(student.id)
        first_join[student.id] = (
            min(current, participant.joined_at) if current else participant.joined_at
        )

    updated = 0
    label = classes_service.PLATFORM_LABEL[cls.platform]
    source = AttendanceSource.IMPORT
    for student_id, joined_at in first_join.items():
        target = _arrival_status(db, cls, joined_at)
        record = _record(db, cls.id, student_id)
        improves = (
            record is None
            or record.status
            in (
                AttendanceStatus.ABSENT,
                AttendanceStatus.EXCUSED,
            )
            or (record.status == AttendanceStatus.LATE and target == AttendanceStatus.PRESENT)
        )
        if improves:
            _apply(
                db,
                cls.id,
                student_id,
                target,
                source,
                actor_id=user.id,
                join_time=joined_at,
                note=f"Imported from the {label} report",
            )
            updated += 1
    db.commit()
    return ImportResult(matched=len(first_join), updated=updated, unmatched=sorted(unmatched))


# --- After class: every invitee gets a record ---


def _has_approved_leave(db: Session, student_id: int, cls: LiveClass) -> bool:
    local_day = classes_service.to_local(cls.starts_at).date()
    stmt = select(LeaveRequest.id).where(
        LeaveRequest.student_id == student_id,
        LeaveRequest.status == LeaveStatus.APPROVED,
        or_(
            LeaveRequest.class_id == cls.id,
            and_(
                LeaveRequest.class_id.is_(None),
                LeaveRequest.teacher_profile_id == cls.teacher_profile_id,
                LeaveRequest.leave_date == local_day,
            ),
        ),
    )
    return db.scalar(stmt.limit(1)) is not None


def finalize_class(db: Session, cls: LiveClass, now: datetime) -> int:
    """Mark every invitee without a record Absent, or Excused with approved leave."""
    marked = {
        r.student_id
        for r in db.scalars(select(AttendanceRecord).where(AttendanceRecord.class_id == cls.id))
    }
    created = 0
    for invitee in cls.invitees:
        if invitee.student_id in marked:
            continue
        if _has_approved_leave(db, invitee.student_id, cls):
            status, source, note = (
                AttendanceStatus.EXCUSED,
                AttendanceSource.LEAVE,
                "Approved leave",
            )
        else:
            status, source, note = AttendanceStatus.ABSENT, AttendanceSource.SYSTEM, "Did not join"
        _apply(db, cls.id, invitee.student_id, status, source, actor_id=None, note=note)
        created += 1
    cls.status = ClassStatus.COMPLETED
    cls.attendance_finalized_at = now
    return created


def finalize_due_classes(db: Session, now: datetime) -> int:
    """Live -> Completed for classes that have ended, with their attendance finalized."""
    due = db.scalars(
        select(LiveClass).where(
            LiveClass.status != ClassStatus.CANCELLED,
            LiveClass.ends_at <= now,
            LiveClass.attendance_finalized_at.is_(None),
        )
    ).all()
    for cls in due:
        finalize_class(db, cls, now)
    return len(due)


# --- Leave requests ---


def leave_read(leave: LeaveRequest) -> LeaveRead:
    return LeaveRead(
        id=leave.id,
        student_id=leave.student_id,
        student_name=leave.student.name,
        teacher_id=leave.teacher_profile_id,
        teacher_name=leave.teacher_profile.name,
        class_id=leave.class_id,
        class_title=leave.live_class.title if leave.live_class else None,
        class_starts_at=leave.live_class.starts_at if leave.live_class else None,
        leave_date=leave.leave_date,
        reason=leave.reason,
        status=leave.status,
        teacher_note=leave.teacher_note,
        created_at=leave.created_at,
        decided_at=leave.decided_at,
    )


def create_leave(db: Session, student: User, data: LeaveCreate) -> LeaveRequest:
    """A student applies for leave for a class or a date, in advance (Section 17.4)."""
    now = clock.utcnow()
    open_statuses = (LeaveStatus.PENDING, LeaveStatus.APPROVED)
    if data.class_id is not None:
        cls = classes_service.get_class_for_viewer(db, student, data.class_id)
        if cls.status == ClassStatus.CANCELLED:
            raise RuleViolation("This class was cancelled")
        if now >= cls.starts_at:
            raise RuleViolation("Apply for leave before the class starts")
        teacher_profile_id = cls.teacher_profile_id
        duplicate = select(LeaveRequest.id).where(
            LeaveRequest.student_id == student.id,
            LeaveRequest.class_id == cls.id,
            LeaveRequest.status.in_(open_statuses),
        )
    else:
        teacher_profile_id = data.teacher_id
        if student.id not in student_ids_for_teacher(
            db, teacher_profile_id, (BookingStatus.ACCEPTED,)
        ):
            raise RuleViolation(
                "You can apply for leave only with a teacher whose booking is active",
                code="no_active_booking",
            )
        if data.leave_date < classes_service.to_local(now).date():
            raise RuleViolation("The leave date cannot be in the past")
        duplicate = select(LeaveRequest.id).where(
            LeaveRequest.student_id == student.id,
            LeaveRequest.class_id.is_(None),
            LeaveRequest.teacher_profile_id == teacher_profile_id,
            LeaveRequest.leave_date == data.leave_date,
            LeaveRequest.status.in_(open_statuses),
        )
    if db.scalar(duplicate.limit(1)) is not None:
        raise Conflict("You have already applied for leave for this", code="duplicate_leave")

    leave = LeaveRequest(
        student_id=student.id,
        teacher_profile_id=teacher_profile_id,
        class_id=data.class_id,
        leave_date=data.leave_date if data.class_id is None else None,
        reason=data.reason.strip(),
    )
    db.add(leave)
    db.flush()
    profile = db.get(TeacherProfile, teacher_profile_id)
    when = (
        f"{leave.live_class.title} on {classes_service.format_when(leave.live_class.starts_at)}"
        if leave.live_class
        else f"classes on {leave.leave_date:%d %b %Y}"
    )
    notify(
        db,
        profile.user_id,
        "Leave request",
        f"{student.name} asked for leave from {when}.",
        link="/teacher/leave-requests",
    )
    db.commit()
    return leave


def list_leaves(
    db: Session, user: User, params: PageParams, status: LeaveStatus | None = None
) -> tuple[list[LeaveRequest], int]:
    stmt = select(LeaveRequest)
    if user.role == UserRole.STUDENT:
        stmt = stmt.where(LeaveRequest.student_id == user.id)
    else:
        profile = teachers_service.get_profile_for_user(db, user)
        stmt = stmt.where(LeaveRequest.teacher_profile_id == profile.id)
    if status is not None:
        stmt = stmt.where(LeaveRequest.status == status)
    return paginate(db, stmt.order_by(LeaveRequest.id.desc()), params)


def _covered_classes(db: Session, leave: LeaveRequest) -> list[LiveClass]:
    if leave.class_id is not None:
        return [leave.live_class] if leave.live_class else []
    start, end = classes_service.local_day_bounds(leave.leave_date)
    invited = select(ClassInvitee.class_id).where(ClassInvitee.student_id == leave.student_id)
    return list(
        db.scalars(
            select(LiveClass).where(
                LiveClass.teacher_profile_id == leave.teacher_profile_id,
                LiveClass.id.in_(invited),
                LiveClass.starts_at >= start,
                LiveClass.starts_at < end,
                LiveClass.status != ClassStatus.CANCELLED,
            )
        )
    )


def decide_leave(
    db: Session, teacher: User, leave_id: int, approve: bool, note: str | None
) -> LeaveRequest:
    profile = teachers_service.get_profile_for_user(db, teacher)
    leave = db.get(LeaveRequest, leave_id)
    if leave is None or leave.teacher_profile_id != profile.id:
        raise NotFound("Leave request not found")
    if leave.status != LeaveStatus.PENDING:
        raise RuleViolation(f"This request is already {leave.status.value}", code="invalid_status")
    now = clock.utcnow()
    leave.status = LeaveStatus.APPROVED if approve else LeaveStatus.REJECTED
    leave.teacher_note = (note or "").strip() or None
    leave.decided_by_id = teacher.id
    leave.decided_at = now

    if approve:
        # Classes already held: Absent becomes Excused. Later ones are excused when they end.
        for cls in _covered_classes(db, leave):
            if now < cls.ends_at:
                continue
            record = _record(db, cls.id, leave.student_id)
            if record is None or record.status == AttendanceStatus.ABSENT:
                _apply(
                    db,
                    cls.id,
                    leave.student_id,
                    AttendanceStatus.EXCUSED,
                    AttendanceSource.LEAVE,
                    actor_id=teacher.id,
                    note="Leave approved",
                )
    verdict = "approved" if approve else "not approved"
    message = f"Your leave request was {verdict}."
    if leave.teacher_note:
        message += f" Note: {leave.teacher_note}"
    notify(db, leave.student_id, f"Leave {verdict}", message, link="/student/attendance")
    db.commit()
    return leave


def cancel_leave(db: Session, student: User, leave_id: int) -> LeaveRequest:
    leave = db.get(LeaveRequest, leave_id)
    if leave is None or leave.student_id != student.id:
        raise NotFound("Leave request not found")
    if leave.status != LeaveStatus.PENDING:
        raise RuleViolation("Only a pending request can be withdrawn", code="invalid_status")
    leave.status = LeaveStatus.CANCELLED
    db.commit()
    return leave


# --- Reports ---


def _counts(now: datetime, *group_by, extra=()):  # noqa: ANN001, ANN202
    """Held / present / late / excused per group, over completed classes and their invitees.
    A missing record on a held class counts as absent."""
    status = AttendanceRecord.status
    stmt = (
        select(
            *group_by,
            func.count(ClassInvitee.id).label("held"),
            func.sum(case((status == AttendanceStatus.PRESENT, 1), else_=0)).label("present"),
            func.sum(case((status == AttendanceStatus.LATE, 1), else_=0)).label("late"),
            func.sum(case((status == AttendanceStatus.EXCUSED, 1), else_=0)).label("excused"),
            *extra,
        )
        .select_from(ClassInvitee)
        .join(LiveClass, LiveClass.id == ClassInvitee.class_id)
        .outerjoin(
            AttendanceRecord,
            and_(
                AttendanceRecord.class_id == ClassInvitee.class_id,
                AttendanceRecord.student_id == ClassInvitee.student_id,
            ),
        )
        .where(LiveClass.status != ClassStatus.CANCELLED, LiveClass.ends_at <= now)
    )
    return stmt.group_by(*group_by) if group_by else stmt


def _row_summary(row) -> AttendanceSummary:  # noqa: ANN001
    return _summary(row.held, row.present, row.late, row.excused)


def _below(summary: AttendanceSummary, minimum: float) -> bool:
    return summary.percent is not None and summary.percent < minimum


def _month_key(value: datetime) -> str:
    return f"{classes_service.to_local(value):%Y-%m}"


def student_report(db: Session, student: User, month: str | None = None) -> StudentReport:
    """My Attendance (Section 17.5): overall %, by teacher, monthly, and a month calendar."""
    now = clock.utcnow()
    if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise RuleViolation("Choose a month as YYYY-MM")
    month = month or _month_key(now)
    mine = ClassInvitee.student_id == student.id

    overall = _row_summary(db.execute(_counts(now).where(mine)).one())
    teacher_rows = db.execute(_counts(now, LiveClass.teacher_profile_id).where(mine)).all()
    profiles = {
        p.id: p
        for p in db.scalars(
            select(TeacherProfile).where(
                TeacherProfile.id.in_([r.teacher_profile_id for r in teacher_rows])
            )
        )
    }
    by_teacher = sorted(
        (
            TeacherAttendanceRow(
                teacher_id=row.teacher_profile_id,
                teacher_name=profiles[row.teacher_profile_id].name,
                summary=_row_summary(row),
            )
            for row in teacher_rows
        ),
        key=lambda r: r.teacher_name.lower(),
    )

    held = db.execute(
        select(LiveClass, AttendanceRecord.status)
        .select_from(ClassInvitee)
        .join(LiveClass, LiveClass.id == ClassInvitee.class_id)
        .outerjoin(
            AttendanceRecord,
            and_(
                AttendanceRecord.class_id == ClassInvitee.class_id,
                AttendanceRecord.student_id == ClassInvitee.student_id,
            ),
        )
        .where(mine, LiveClass.status != ClassStatus.CANCELLED, LiveClass.ends_at <= now)
        .order_by(LiveClass.starts_at)
    ).all()

    per_month: dict[str, list[AttendanceStatus]] = defaultdict(list)
    days = []
    for cls, status in held:
        status = status or AttendanceStatus.ABSENT
        key = _month_key(cls.starts_at)
        per_month[key].append(status)
        if key == month:
            days.append(
                CalendarEntry(
                    date=classes_service.to_local(cls.starts_at).date(),
                    class_id=cls.id,
                    title=cls.title,
                    subject=cls.subject,
                    teacher_name=cls.teacher_profile.name,
                    starts_at=cls.starts_at,
                    status=status,
                )
            )
    monthly = [
        MonthAttendance(
            month=key,
            summary=_summary(
                len(statuses),
                statuses.count(AttendanceStatus.PRESENT),
                statuses.count(AttendanceStatus.LATE),
                statuses.count(AttendanceStatus.EXCUSED),
            ),
        )
        for key, statuses in sorted(per_month.items(), reverse=True)[:MONTHS_SHOWN]
    ]
    return StudentReport(
        minimum_percent=_minimum_percent(db),
        overall=overall,
        by_teacher=by_teacher,
        monthly=monthly,
        month=month,
        days=days,
    )


def teacher_students(db: Session, teacher: User) -> list[StudentAttendanceRow]:
    """Student-wise attendance % for the teacher's classes; flags those below the minimum."""
    profile = teachers_service.get_profile_for_user(db, teacher)
    now = clock.utcnow()
    minimum = _minimum_percent(db)
    rows = db.execute(
        _counts(now, ClassInvitee.student_id).where(LiveClass.teacher_profile_id == profile.id)
    ).all()
    users = {
        u.id: u for u in db.scalars(select(User).where(User.id.in_([r.student_id for r in rows])))
    }
    result = []
    for row in rows:
        summary = _row_summary(row)
        user = users[row.student_id]
        result.append(
            StudentAttendanceRow(
                student_id=user.id,
                name=user.name,
                email=user.email,
                summary=summary,
                below_minimum=_below(summary, minimum),
            )
        )
    return sorted(result, key=lambda r: r.name.lower())


def _class_rows(db: Session, classes: list[LiveClass], now: datetime) -> list[ClassAttendanceRow]:
    counts = {
        row.class_id: _row_summary(row)
        for row in db.execute(
            _counts(now, ClassInvitee.class_id).where(
                ClassInvitee.class_id.in_([c.id for c in classes])
            )
        ).all()
    }
    empty = _summary(0, 0, 0, 0)
    return [
        ClassAttendanceRow(
            class_id=cls.id,
            title=cls.title,
            subject=cls.subject,
            starts_at=cls.starts_at,
            teacher_name=cls.teacher_profile.name,
            summary=counts.get(cls.id, empty),
        )
        for cls in classes
    ]


def _held_classes_stmt(now: datetime, teacher_profile_id: int):  # noqa: ANN202
    return (
        select(LiveClass)
        .where(
            LiveClass.teacher_profile_id == teacher_profile_id,
            LiveClass.status != ClassStatus.CANCELLED,
            LiveClass.ends_at <= now,
        )
        .order_by(LiveClass.starts_at.desc(), LiveClass.id.desc())
    )


def teacher_classes(
    db: Session, teacher: User, params: PageParams
) -> tuple[list[ClassAttendanceRow], int]:
    """Class-wise attendance lists for the teacher (newest first)."""
    profile = teachers_service.get_profile_for_user(db, teacher)
    now = clock.utcnow()
    classes, total = paginate(db, _held_classes_stmt(now, profile.id), params)
    return _class_rows(db, classes, now), total


def admin_overview(db: Session) -> AdminOverview:
    """Platform-wide attendance by teacher and by student (Section 17.5)."""
    now = clock.utcnow()
    minimum = _minimum_percent(db)
    totals = _row_summary(db.execute(_counts(now)).one())

    teacher_rows = db.execute(
        _counts(
            now,
            LiveClass.teacher_profile_id,
            extra=(func.count(func.distinct(LiveClass.id)).label("classes"),),
        )
    ).all()
    profiles = {
        p.id: p
        for p in db.scalars(
            select(TeacherProfile).where(
                TeacherProfile.id.in_([r.teacher_profile_id for r in teacher_rows])
            )
        )
    }
    teachers = sorted(
        (
            AdminTeacherRow(
                teacher_id=row.teacher_profile_id,
                name=profiles[row.teacher_profile_id].name,
                classes_held=row.classes,
                summary=_row_summary(row),
            )
            for row in teacher_rows
        ),
        key=lambda r: r.name.lower(),
    )

    student_rows = db.execute(_counts(now, ClassInvitee.student_id)).all()
    users = {
        u.id: u
        for u in db.scalars(select(User).where(User.id.in_([r.student_id for r in student_rows])))
    }
    students = []
    for row in student_rows:
        summary = _row_summary(row)
        user = users[row.student_id]
        students.append(
            StudentAttendanceRow(
                student_id=user.id,
                name=user.name,
                email=user.email,
                summary=summary,
                below_minimum=_below(summary, minimum),
            )
        )
    students.sort(key=lambda r: (r.summary.percent is None, r.summary.percent or 0, r.name.lower()))
    return AdminOverview(
        minimum_percent=minimum,
        totals=totals,
        teachers=teachers,
        students=students[:MAX_ADMIN_STUDENT_ROWS],
    )


# --- Excel exports ---

_SUMMARY_HEADERS = ["Classes held", "Present", "Late", "Absent", "Excused", "Attendance %"]


def _summary_cells(summary: AttendanceSummary) -> list:
    return [
        summary.held,
        summary.present,
        summary.late,
        summary.absent,
        summary.excused,
        summary.percent if summary.percent is not None else "",
    ]


def _local_text(value: datetime) -> str:
    return f"{classes_service.to_local(value):%Y-%m-%d %H:%M}"


def teacher_export(db: Session, teacher: User, kind: str) -> Response:
    if kind == "students":
        rows = teacher_students(db, teacher)
        return xlsx_response(
            "attendance-by-student",
            ["Student", "Email", *_SUMMARY_HEADERS, "Below minimum"],
            [
                [r.name, r.email, *_summary_cells(r.summary), "Yes" if r.below_minimum else "No"]
                for r in rows
            ],
        )
    profile = teachers_service.get_profile_for_user(db, teacher)
    now = clock.utcnow()
    classes = list(db.scalars(_held_classes_stmt(now, profile.id).limit(5000)))
    return xlsx_response(
        "attendance-by-class",
        ["Date and time", "Class", "Subject", "Invited", *_SUMMARY_HEADERS[1:]],
        [
            [_local_text(r.starts_at), r.title, r.subject, *_summary_cells(r.summary)]
            for r in _class_rows(db, classes, now)
        ],
    )


def admin_export(db: Session, kind: str) -> Response:
    overview = admin_overview(db)
    if kind == "teachers":
        return xlsx_response(
            "attendance-by-teacher",
            ["Teacher", "Classes held", "Student places", *_SUMMARY_HEADERS[1:]],
            [[r.name, r.classes_held, *_summary_cells(r.summary)] for r in overview.teachers],
        )
    return xlsx_response(
        "attendance-by-student",
        ["Student", "Email", *_SUMMARY_HEADERS, "Below minimum"],
        [
            [r.name, r.email, *_summary_cells(r.summary), "Yes" if r.below_minimum else "No"]
            for r in overview.students
        ],
    )


# --- Low-attendance alerts (job) ---


def send_low_attendance_alerts(db: Session, now: datetime) -> int:
    """Alert the student, and the parent, when attendance with a teacher falls below the
    minimum (Section 17.6). At most once a month per student and teacher."""
    minimum = _minimum_percent(db)
    period = _month_key(now)
    already = {
        (a.student_id, a.teacher_profile_id)
        for a in db.scalars(select(AttendanceAlert).where(AttendanceAlert.period == period))
    }
    sent = 0
    for row in db.execute(
        _counts(now, ClassInvitee.student_id, LiveClass.teacher_profile_id)
    ).all():
        key = (row.student_id, row.teacher_profile_id)
        summary = _row_summary(row)
        if key in already or summary.held - summary.excused < MIN_CLASSES_FOR_ALERT:
            continue
        if not _below(summary, minimum):
            continue
        student = db.get(User, row.student_id)
        teacher = db.get(TeacherProfile, row.teacher_profile_id)
        if student is None or teacher is None:
            continue
        message = (
            f"Attendance in {teacher.name}'s classes is {summary.percent:g}%, "
            f"below the required {minimum:g}%."
        )
        notify(db, student.id, "Attendance below minimum", message, link="/student/attendance")
        notify_parent(db, student, "Attendance below minimum", message)
        db.add(
            AttendanceAlert(
                student_id=student.id,
                teacher_profile_id=teacher.id,
                period=period,
                percent=Decimal(str(summary.percent)),
                sent_at=now,
            )
        )
        sent += 1
    return sent


def attendance_summary(
    db: Session,
    student_id: int,
    teacher_profile_id: int | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> AttendanceSummary:
    """One student's attendance, optionally for one teacher and a time range (for other
    modules, e.g. certificate conditions)."""
    now = clock.utcnow()
    stmt = _counts(now).where(ClassInvitee.student_id == student_id)
    if teacher_profile_id is not None:
        stmt = stmt.where(LiveClass.teacher_profile_id == teacher_profile_id)
    if since is not None:
        stmt = stmt.where(LiveClass.starts_at >= since)
    if until is not None:
        stmt = stmt.where(LiveClass.starts_at <= until)
    return _row_summary(db.execute(stmt).one())
