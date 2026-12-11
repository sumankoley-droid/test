"""Online classes (Section 14): scheduling and recurring series, meeting links, invitees,
rescheduling and cancelling, recordings, study material, reminders and status.

Time: every stored datetime is naive UTC. Calendar days and "today" use APP_TIMEZONE.
Call `clock.utcnow()` through the module (not a bound import) so tests can move time.
"""

import math
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.exceptions import Conflict, NotFound, PermissionDenied, RuleViolation
from app.core.pagination import PageParams, paginate
from app.core.storage import resolve_private_file, save_private_file
from app.modules.admin.platform_settings import get_setting
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.batches.schemas import Audience
from app.modules.batches.service import resolve_audience
from app.modules.bookings.models import BookingStatus
from app.modules.classes.models import (
    ClassInvitee,
    ClassMaterial,
    ClassPlatform,
    ClassStatus,
    LiveClass,
)
from app.modules.classes.schemas import (
    ClassCreate,
    ClassDetail,
    ClassSummary,
    ClassUpdate,
    ClassView,
    InviteeRead,
    MaterialLinkCreate,
    MaterialRead,
    RepeatRule,
    RescheduleRequest,
)
from app.modules.integrations import meetings
from app.modules.notifications.service import notify
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile, TeacherStatus
from app.modules.users.models import User, UserRole

# Invitations need an Accepted booking (Section 14.2).
INVITE_STATUSES = (BookingStatus.ACCEPTED,)
WEEKDAY_INDEX = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
MAX_SERIES_CLASSES = 100
MAX_MATERIALS = 30
MAX_CALENDAR_DAYS = 62
PLATFORM_LABEL = {ClassPlatform.GOOGLE_MEET: "Google Meet", ClassPlatform.ZOOM: "Zoom"}
# Where recordings may be shared from (Section 14.6: Google Drive or Zoom cloud recordings).
RECORDING_HOSTS = ("drive.google.com", "docs.google.com", "zoom.us", "youtube.com", "youtu.be")

_TZ = ZoneInfo(settings.app_timezone)


# --- Time helpers ---


def to_local(value: datetime) -> datetime:
    """Naive UTC -> aware datetime in the platform time zone."""
    return value.replace(tzinfo=UTC).astimezone(_TZ)


def from_local(value: datetime) -> datetime:
    """Aware datetime -> naive UTC."""
    return value.astimezone(UTC).replace(tzinfo=None)


def local_day_bounds(day: date) -> tuple[datetime, datetime]:
    """The UTC range [start, end) of a calendar day in the platform time zone."""
    start = datetime(day.year, day.month, day.day, tzinfo=_TZ)
    return from_local(start), from_local(start + timedelta(days=1))


def format_when(value: datetime) -> str:
    local = to_local(value)
    return f"{local:%a %d %b %Y}, {local.strftime('%I:%M %p').lstrip('0')}"


def format_time(value: datetime) -> str:
    return to_local(value).strftime("%I:%M %p").lstrip("0")


# --- Links ---


def _parsed(url: str):  # noqa: ANN202
    try:
        parts = urlparse(url.strip())
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return None
    if port not in (None, 443):
        return None
    return parts


def validate_meeting_url(platform: ClassPlatform, url: str) -> str:
    """Only real Google Meet or Zoom links, so harmful links cannot be shared (Section 14.3)."""
    parts = _parsed(url)
    host = parts.hostname.lower() if parts else ""
    if platform == ClassPlatform.GOOGLE_MEET:
        valid = host == "meet.google.com" and re.fullmatch(r"/[A-Za-z0-9-]{3,}", parts.path or "")
        message = "Enter a Google Meet link, like https://meet.google.com/abc-defg-hij"
    else:
        valid = (host == "zoom.us" or host.endswith(".zoom.us")) and re.fullmatch(
            r"/(j|w|s|my)/[A-Za-z0-9._-]+/?", parts.path or ""
        )
        message = "Enter a Zoom meeting link, like https://us02web.zoom.us/j/1234567890"
    if not (parts and valid):
        raise RuleViolation(message, code="invalid_meeting_link")
    return url.strip()


def validate_recording_url(url: str) -> str:
    parts = _parsed(url)
    host = parts.hostname.lower() if parts else ""
    if not any(host == h or host.endswith(f".{h}") for h in RECORDING_HOSTS):
        raise RuleViolation(
            "Share the recording from Google Drive, Zoom or YouTube (an https link)",
            code="invalid_recording_link",
        )
    return url.strip()


def validate_https_url(url: str) -> str:
    if _parsed(url) is None:
        raise RuleViolation("Enter a full https:// link", code="invalid_link")
    return url.strip()


# --- Status and access ---


def display_status(cls: LiveClass, now: datetime) -> ClassStatus:
    """The status as of `now`, whether or not the status job has run yet."""
    if cls.status in (ClassStatus.CANCELLED, ClassStatus.COMPLETED):
        return cls.status
    if now >= cls.ends_at:
        return ClassStatus.COMPLETED
    if now >= cls.starts_at:
        return ClassStatus.LIVE
    return ClassStatus.SCHEDULED


def join_opens_minutes(db: Session) -> int:
    return int(get_setting(db, "attendance.join_opens_minutes"))


def join_window(cls: LiveClass, opens_minutes: int) -> tuple[datetime, datetime]:
    """Students can join from `opens_minutes` before the start until the class ends."""
    return cls.starts_at - timedelta(minutes=opens_minutes), cls.ends_at


def is_invited(cls: LiveClass, student_id: int) -> bool:
    return any(invitee.student_id == student_id for invitee in cls.invitees)


def get_class_for_teacher(db: Session, teacher: User, class_id: int) -> LiveClass:
    profile = teachers_service.get_profile_for_user(db, teacher)
    cls = db.get(LiveClass, class_id)
    if cls is None or cls.teacher_profile_id != profile.id:
        raise NotFound("Class not found")
    return cls


def get_class_for_viewer(db: Session, user: User, class_id: int) -> LiveClass:
    """The teacher's own class, a class the student is invited to, or any class for admins.
    Anyone else is told the class does not exist."""
    if user.role == UserRole.TEACHER:
        return get_class_for_teacher(db, user, class_id)
    cls = db.get(LiveClass, class_id)
    if cls is None or (user.role == UserRole.STUDENT and not is_invited(cls, user.id)):
        raise NotFound("Class not found")
    return cls


def _approved_profile(db: Session, teacher: User) -> TeacherProfile:
    profile = teachers_service.get_profile_for_user(db, teacher)
    if profile.status != TeacherStatus.APPROVED:
        raise PermissionDenied(
            "Only approved teachers can schedule classes", code="teacher_not_approved"
        )
    return profile


def _require_editable(cls: LiveClass, now: datetime) -> None:
    if display_status(cls, now) != ClassStatus.SCHEDULED:
        raise RuleViolation(
            "Only a class that has not started can be changed", code="class_not_editable"
        )


def _check_no_overlap(
    db: Session,
    teacher_profile_id: int,
    starts_at: datetime,
    ends_at: datetime,
    exclude_id: int | None = None,
) -> None:
    """Two classes of the same teacher cannot overlap (Section 14.7)."""
    stmt = select(LiveClass).where(
        LiveClass.teacher_profile_id == teacher_profile_id,
        LiveClass.status != ClassStatus.CANCELLED,
        LiveClass.starts_at < ends_at,
        LiveClass.ends_at > starts_at,
    )
    if exclude_id is not None:
        stmt = stmt.where(LiveClass.id != exclude_id)
    clash = db.scalars(stmt.order_by(LiveClass.starts_at).limit(1)).first()
    if clash is not None:
        raise Conflict(
            f'This overlaps your class "{clash.title}" on {format_when(clash.starts_at)}',
            code="class_overlap",
        )


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


# --- Scheduling ---


def _occurrences(first: datetime, repeat: RepeatRule) -> list[datetime]:
    """Start times of a series: the first class's local time of day, on each chosen weekday
    from the first class's date until `repeat.until`."""
    local_first = to_local(first)
    if repeat.until < local_first.date():
        raise RuleViolation("The series must end on or after the first class")
    if repeat.until > local_first.date() + timedelta(days=366):
        raise RuleViolation("A series can run for up to one year")
    days = {WEEKDAY_INDEX[d] for d in repeat.weekdays}
    starts = []
    day = local_first.date()
    while day <= repeat.until:
        if day.weekday() in days:
            local = datetime(
                day.year, day.month, day.day, local_first.hour, local_first.minute, tzinfo=_TZ
            )
            starts.append(from_local(local))
        day += timedelta(days=1)
    if not starts:
        raise RuleViolation("No class falls on the chosen days before the end date")
    if len(starts) > MAX_SERIES_CLASSES:
        raise RuleViolation(f"A series can have at most {MAX_SERIES_CLASSES} classes")
    return starts


def _meeting_links(
    db: Session, teacher_profile_id: int, data: ClassCreate, starts: list[datetime]
) -> list[meetings.MeetingDetails]:
    if not data.auto_create_link:
        if not data.meeting_url:
            raise RuleViolation(
                "Paste the meeting link, or choose to create it automatically",
                code="meeting_link_required",
            )
        link = meetings.MeetingDetails(
            join_url=validate_meeting_url(data.platform, data.meeting_url),
            meeting_id=_clean(data.meeting_id),
            passcode=_clean(data.passcode),
        )
        return [link] * len(starts)

    def create(start: datetime) -> meetings.MeetingDetails:
        details = meetings.create_meeting(
            db,
            teacher_profile_id,
            data.platform,
            title=data.title,
            starts_at=start,
            duration_minutes=data.duration_minutes,
        )
        validate_meeting_url(data.platform, details.join_url)
        return details

    if data.repeat is not None and data.repeat.link_per_class:
        return [create(start) for start in starts]
    shared = create(starts[0])
    return [shared] * len(starts)


def schedule(db: Session, teacher: User, data: ClassCreate) -> list[LiveClass]:
    """Schedule one class, or a recurring series (Section 14.3)."""
    profile = _approved_profile(db, teacher)
    now = clock.utcnow()
    if data.starts_at < now:
        raise RuleViolation("Choose a start time in the future")
    starts = _occurrences(data.starts_at, data.repeat) if data.repeat else [data.starts_at]
    duration = timedelta(minutes=data.duration_minutes)
    for start in starts:
        _check_no_overlap(db, profile.id, start, start + duration)
    student_ids = resolve_audience(db, profile.id, data.audience, statuses=INVITE_STATUSES)
    links = _meeting_links(db, profile.id, data, starts)  # last: may call Google or Zoom

    series_id = str(uuid.uuid4()) if len(starts) > 1 else None
    created = []
    for start, link in zip(starts, links, strict=True):
        cls = LiveClass(
            teacher_profile_id=profile.id,
            title=data.title.strip(),
            topic=_clean(data.topic),
            subject=data.subject,
            notes=_clean(data.notes),
            starts_at=start,
            ends_at=start + duration,
            duration_minutes=data.duration_minutes,
            platform=data.platform,
            meeting_url=link.join_url,
            meeting_id=link.meeting_id,
            passcode=link.passcode,
            link_auto_created=data.auto_create_link,
            provider_ref=link.provider_ref,
            series_id=series_id,
            status=ClassStatus.SCHEDULED,
            invitees=[ClassInvitee(student_id=sid) for sid in student_ids],
        )
        db.add(cls)
        created.append(cls)
    db.flush()
    _announce_new(db, created, student_ids, profile.name)
    db.commit()
    return created


def _announce_new(
    db: Session, classes: list[LiveClass], student_ids: list[int], teacher_name: str
) -> None:
    first, last = classes[0], classes[-1]
    if len(classes) == 1:
        title = "Class scheduled"
        when = format_when(first.starts_at)
        message = f"{first.title} ({first.subject}) with {teacher_name} on {when}."
        link = f"/student/classes/{first.id}"
    else:
        weekdays = sorted({to_local(c.starts_at).weekday() for c in classes})
        names = ", ".join(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][d] for d in weekdays)
        title = "Classes scheduled"
        message = (
            f"{first.title} ({first.subject}) with {teacher_name}: {len(classes)} classes on "
            f"{names} at {format_time(first.starts_at)}, from {to_local(first.starts_at):%d %b} "
            f"to {to_local(last.starts_at):%d %b %Y}."
        )
        link = "/student/classes"
    for student_id in student_ids:
        notify(db, student_id, title, message, link=link)


def update_class(db: Session, teacher: User, class_id: int, data: ClassUpdate) -> LiveClass:
    cls = get_class_for_teacher(db, teacher, class_id)
    _require_editable(cls, clock.utcnow())
    url = validate_meeting_url(data.platform, data.meeting_url)
    if url != cls.meeting_url or data.platform != cls.platform:
        # The teacher replaced the link by hand: no provider report to import any more.
        cls.link_auto_created = False
        cls.provider_ref = None
    cls.title = data.title.strip()
    cls.topic = _clean(data.topic)
    cls.subject = data.subject
    cls.platform = data.platform
    cls.meeting_url = url
    cls.meeting_id = _clean(data.meeting_id)
    cls.passcode = _clean(data.passcode)
    cls.notes = _clean(data.notes)
    db.commit()
    return cls


def set_invitees(db: Session, teacher: User, class_id: int, audience: Audience) -> LiveClass:
    cls = get_class_for_teacher(db, teacher, class_id)
    _require_editable(cls, clock.utcnow())
    student_ids = resolve_audience(db, cls.teacher_profile_id, audience, statuses=INVITE_STATUSES)
    existing = {invitee.student_id: invitee for invitee in cls.invitees}
    cls.invitees = [existing.get(sid) or ClassInvitee(student_id=sid) for sid in student_ids]
    for student_id in student_ids:
        if student_id not in existing:
            notify(
                db,
                student_id,
                "Class scheduled",
                f"{cls.title} ({cls.subject}) with {cls.teacher_profile.name} "
                f"on {format_when(cls.starts_at)}.",
                link=f"/student/classes/{cls.id}",
            )
    db.commit()
    return cls


def reschedule(db: Session, teacher: User, class_id: int, data: RescheduleRequest) -> LiveClass:
    cls = get_class_for_teacher(db, teacher, class_id)
    now = clock.utcnow()
    _require_editable(cls, now)
    if data.starts_at < now:
        raise RuleViolation("Choose a new time in the future")
    duration = data.duration_minutes or cls.duration_minutes
    ends_at = data.starts_at + timedelta(minutes=duration)
    _check_no_overlap(db, cls.teacher_profile_id, data.starts_at, ends_at, exclude_id=cls.id)

    old_start = cls.starts_at
    cls.starts_at = data.starts_at
    cls.ends_at = ends_at
    cls.duration_minutes = duration
    cls.rescheduled_at = now
    cls.reminder_60_sent_at = None  # remind again for the new time
    cls.reminder_10_sent_at = None
    for invitee in cls.invitees:
        notify(
            db,
            invitee.student_id,
            "Class rescheduled",
            f"{cls.title} moved from {format_when(old_start)} to {format_when(cls.starts_at)}.",
            link=f"/student/classes/{cls.id}",
            sms=True,
        )
    db.commit()
    return cls


def cancel(db: Session, teacher: User, class_id: int, reason: str, whole_series: bool) -> LiveClass:
    """Cancel a class (and optionally the rest of its series); invitees are told at once."""
    cls = get_class_for_teacher(db, teacher, class_id)
    now = clock.utcnow()
    _require_editable(cls, now)
    targets = [cls]
    if whole_series and cls.series_id:
        later = db.scalars(
            select(LiveClass)
            .where(
                LiveClass.series_id == cls.series_id,
                LiveClass.starts_at > cls.starts_at,
                LiveClass.status == ClassStatus.SCHEDULED,
            )
            .order_by(LiveClass.starts_at)
        ).all()
        targets += [c for c in later if display_status(c, now) == ClassStatus.SCHEDULED]

    reason = reason.strip()
    by_student: dict[int, list[LiveClass]] = {}
    for target in targets:
        target.status = ClassStatus.CANCELLED
        target.cancel_reason = reason
        target.cancelled_at = now
        for invitee in target.invitees:
            by_student.setdefault(invitee.student_id, []).append(target)
    for student_id, cancelled in by_student.items():
        if len(cancelled) == 1:
            message = (
                f"{cancelled[0].title} on {format_when(cancelled[0].starts_at)} was cancelled."
            )
        else:
            message = (
                f"{len(cancelled)} classes of {cancelled[0].title} from "
                f"{format_when(cancelled[0].starts_at)} were cancelled."
            )
        notify(
            db,
            student_id,
            "Class cancelled",
            f"{message} Reason: {reason}",
            link="/student/classes",
            sms=True,
        )
    db.commit()
    return cls


def set_recording(db: Session, teacher: User, class_id: int, recording_url: str) -> LiveClass:
    """Past classes cannot be edited, but a recording link can still be added (Section 14.7)."""
    cls = get_class_for_teacher(db, teacher, class_id)
    status = display_status(cls, clock.utcnow())
    if status == ClassStatus.CANCELLED:
        raise RuleViolation("This class was cancelled")
    if status == ClassStatus.SCHEDULED:
        raise RuleViolation("Add the recording once the class has started")
    url = validate_recording_url(recording_url)
    if url != cls.recording_url:
        cls.recording_url = url
        for invitee in cls.invitees:
            notify(
                db,
                invitee.student_id,
                "Class recording shared",
                f"The recording of {cls.title} ({to_local(cls.starts_at):%d %b}) is ready.",
                link=f"/student/classes/{cls.id}",
            )
    db.commit()
    return cls


# --- Study material ---


def _material_class(db: Session, teacher: User, class_id: int) -> LiveClass:
    cls = get_class_for_teacher(db, teacher, class_id)
    if cls.status == ClassStatus.CANCELLED:
        raise RuleViolation("This class was cancelled")
    if len(cls.materials) >= MAX_MATERIALS:
        raise RuleViolation(f"A class can have at most {MAX_MATERIALS} materials")
    return cls


def _announce_material(db: Session, cls: LiveClass, material: ClassMaterial) -> None:
    for invitee in cls.invitees:
        notify(
            db,
            invitee.student_id,
            "Study material shared",
            f'"{material.title}" was added to {cls.title} ({to_local(cls.starts_at):%d %b}).',
            link=f"/student/classes/{cls.id}",
        )


def add_material_link(
    db: Session, teacher: User, class_id: int, data: MaterialLinkCreate
) -> ClassMaterial:
    cls = _material_class(db, teacher, class_id)
    material = ClassMaterial(title=data.title.strip(), url=validate_https_url(data.url))
    cls.materials.append(material)
    db.flush()
    _announce_material(db, cls, material)
    db.commit()
    return material


def add_material_file(
    db: Session, teacher: User, class_id: int, title: str, upload: UploadFile
) -> ClassMaterial:
    cls = _material_class(db, teacher, class_id)
    stored_path = save_private_file(upload, f"class-materials/{cls.id}")
    original = (upload.filename or "material")[:255]
    material = ClassMaterial(
        title=(title.strip() or original)[:200], file_path=stored_path, original_name=original
    )
    cls.materials.append(material)
    db.flush()
    _announce_material(db, cls, material)
    db.commit()
    return material


def delete_material(db: Session, teacher: User, class_id: int, material_id: int) -> None:
    cls = get_class_for_teacher(db, teacher, class_id)
    material = next((m for m in cls.materials if m.id == material_id), None)
    if material is None:
        raise NotFound("Material not found")
    file_path = material.file_path
    cls.materials.remove(material)
    db.commit()
    if file_path:
        try:
            resolve_private_file(file_path).unlink(missing_ok=True)
        except NotFound:
            pass


def material_file(db: Session, user: User, class_id: int, material_id: int) -> tuple[Path, str]:
    """Only the teacher, invited students and admins can download (files are private)."""
    cls = get_class_for_viewer(db, user, class_id)
    material = next((m for m in cls.materials if m.id == material_id), None)
    if material is None or not material.file_path:
        raise NotFound("File not found")
    return resolve_private_file(material.file_path), material.original_name or material.title


# --- Lists and calendar ---


def _scoped(db: Session, user: User):  # noqa: ANN202
    stmt = select(LiveClass)
    if user.role == UserRole.TEACHER:
        profile = teachers_service.get_profile_for_user(db, user)
        stmt = stmt.where(LiveClass.teacher_profile_id == profile.id)
    elif user.role == UserRole.STUDENT:
        invited = select(ClassInvitee.class_id).where(ClassInvitee.student_id == user.id)
        stmt = stmt.where(LiveClass.id.in_(invited))
    return stmt


def list_classes(
    db: Session, user: User, view: ClassView, params: PageParams
) -> tuple[list[LiveClass], int]:
    """My Classes: Today, Upcoming and Past (Section 14.4)."""
    now = clock.utcnow()
    stmt = _scoped(db, user)
    if view == "upcoming":
        stmt = stmt.where(LiveClass.ends_at > now).order_by(LiveClass.starts_at, LiveClass.id)
    elif view == "today":
        start, end = local_day_bounds(to_local(now).date())
        stmt = stmt.where(LiveClass.starts_at >= start, LiveClass.starts_at < end).order_by(
            LiveClass.starts_at, LiveClass.id
        )
    elif view == "past":
        stmt = stmt.where(LiveClass.ends_at <= now).order_by(
            LiveClass.starts_at.desc(), LiveClass.id.desc()
        )
    else:
        stmt = stmt.order_by(LiveClass.starts_at.desc(), LiveClass.id.desc())
    return paginate(db, stmt, params)


def calendar(db: Session, user: User, start: date, end: date) -> list[LiveClass]:
    if end < start:
        raise RuleViolation("The end date must be on or after the start date")
    if (end - start).days > MAX_CALENDAR_DAYS:
        raise RuleViolation(f"Choose at most {MAX_CALENDAR_DAYS} days")
    low, _ = local_day_bounds(start)
    _, high = local_day_bounds(end)
    stmt = (
        _scoped(db, user)
        .where(LiveClass.starts_at >= low, LiveClass.starts_at < high)
        .order_by(LiveClass.starts_at, LiveClass.id)
    )
    return list(db.scalars(stmt))


def admin_list(
    db: Session,
    params: PageParams,
    status: ClassStatus | None = None,
    teacher_id: int | None = None,
    q: str | None = None,
) -> tuple[list[LiveClass], int]:
    """All Classes for the admin. Status filters go by time, like display_status."""
    now = clock.utcnow()
    stmt = select(LiveClass)
    active = LiveClass.status != ClassStatus.CANCELLED
    if status == ClassStatus.CANCELLED:
        stmt = stmt.where(LiveClass.status == ClassStatus.CANCELLED)
    elif status == ClassStatus.SCHEDULED:
        stmt = stmt.where(active, LiveClass.starts_at > now)
    elif status == ClassStatus.LIVE:
        stmt = stmt.where(active, LiveClass.starts_at <= now, LiveClass.ends_at > now)
    elif status == ClassStatus.COMPLETED:
        stmt = stmt.where(active, LiveClass.ends_at <= now)
    if teacher_id is not None:
        stmt = stmt.where(LiveClass.teacher_profile_id == teacher_id)
    if q:
        term = q.strip()
        stmt = stmt.where(
            or_(
                LiveClass.title.contains(term, autoescape=True),
                LiveClass.subject.contains(term, autoescape=True),
            )
        )
    return paginate(db, stmt.order_by(LiveClass.starts_at.desc(), LiveClass.id.desc()), params)


# --- Responses ---


def _my_attendance(
    db: Session, viewer: User, classes: list[LiveClass]
) -> dict[int, AttendanceStatus]:
    if viewer.role != UserRole.STUDENT or not classes:
        return {}
    rows = db.execute(
        select(AttendanceRecord.class_id, AttendanceRecord.status).where(
            AttendanceRecord.student_id == viewer.id,
            AttendanceRecord.class_id.in_([c.id for c in classes]),
        )
    ).all()
    return {class_id: status for class_id, status in rows}


def summaries(db: Session, classes: list[LiveClass], viewer: User) -> list[ClassSummary]:
    now = clock.utcnow()
    opens = join_opens_minutes(db)
    attendance = _my_attendance(db, viewer, classes)
    is_student = viewer.role == UserRole.STUDENT
    result = []
    for cls in classes:
        status = display_status(cls, now)
        opens_at, closes_at = join_window(cls, opens)
        result.append(
            ClassSummary(
                id=cls.id,
                title=cls.title,
                topic=cls.topic,
                subject=cls.subject,
                starts_at=cls.starts_at,
                ends_at=cls.ends_at,
                duration_minutes=cls.duration_minutes,
                platform=cls.platform,
                status=status,
                teacher_id=cls.teacher_profile_id,
                teacher_name=cls.teacher_profile.name,
                invitee_count=len(cls.invitees),
                series_id=cls.series_id,
                has_recording=bool(cls.recording_url),
                materials_count=len(cls.materials),
                join_opens_at=opens_at,
                can_join=is_student
                and status in (ClassStatus.SCHEDULED, ClassStatus.LIVE)
                and opens_at <= now < closes_at,
                my_attendance=attendance.get(cls.id) if is_student else None,
                cancel_reason=cls.cancel_reason,
            )
        )
    return result


def detail(db: Session, cls: LiveClass, viewer: User) -> ClassDetail:
    summary = summaries(db, [cls], viewer)[0]
    staff = viewer.role in (UserRole.TEACHER, UserRole.ADMIN)
    return ClassDetail(
        **summary.model_dump(),
        notes=cls.notes,
        meeting_url=cls.meeting_url if staff else None,
        meeting_id=cls.meeting_id if staff else None,
        passcode=cls.passcode if staff else None,
        link_auto_created=cls.link_auto_created,
        recording_url=cls.recording_url,
        rescheduled_at=cls.rescheduled_at,
        materials=[
            MaterialRead(
                id=m.id,
                title=m.title,
                url=m.url,
                has_file=bool(m.file_path),
                original_name=m.original_name,
                created_at=m.created_at,
            )
            for m in cls.materials
        ],
        invitees=[
            InviteeRead(id=i.student.id, name=i.student.name, email=i.student.email)
            for i in sorted(cls.invitees, key=lambda i: i.student.name.lower())
        ]
        if staff
        else [],
        can_edit=viewer.role == UserRole.TEACHER and summary.status == ClassStatus.SCHEDULED,
    )


# --- Jobs ---


def mark_live(db: Session, now: datetime) -> int:
    """Scheduled -> Live once a class starts. (Live -> Completed happens when attendance is
    finalized, in attendance.service.finalize_due_classes.)"""
    result = db.execute(
        update(LiveClass)
        .where(
            LiveClass.status == ClassStatus.SCHEDULED,
            LiveClass.starts_at <= now,
            LiveClass.ends_at > now,
        )
        .values(status=ClassStatus.LIVE)
    )
    return result.rowcount or 0


def send_due_reminders(db: Session, now: datetime) -> int:
    """Reminders 1 hour and 10 minutes before class (Section 14.6). Each is sent once."""
    soon = db.scalars(
        select(LiveClass).where(
            LiveClass.status == ClassStatus.SCHEDULED,
            LiveClass.starts_at > now,
            LiveClass.starts_at <= now + timedelta(minutes=60),
            or_(LiveClass.reminder_60_sent_at.is_(None), LiveClass.reminder_10_sent_at.is_(None)),
        )
    ).all()
    sent = 0
    for cls in soon:
        minutes = math.ceil((cls.starts_at - now).total_seconds() / 60)
        if minutes <= 10:
            if cls.reminder_10_sent_at is None:
                _remind(db, cls, f"Class starts in {minutes} minutes", sms=True)
                sent += 1
                cls.reminder_10_sent_at = now
            cls.reminder_60_sent_at = cls.reminder_60_sent_at or now
        elif cls.reminder_60_sent_at is None:
            # Skip the 1-hour reminder when the class was only just announced.
            if (cls.rescheduled_at or cls.created_at) <= cls.starts_at - timedelta(minutes=55):
                label = "about 1 hour" if minutes > 45 else f"{minutes} minutes"
                _remind(db, cls, f"Class starts in {label}", sms=False)
                sent += 1
            cls.reminder_60_sent_at = now
    return sent


def _remind(db: Session, cls: LiveClass, title: str, *, sms: bool) -> None:
    for invitee in cls.invitees:
        notify(
            db,
            invitee.student_id,
            title,
            f"{cls.title} ({cls.subject}) with {cls.teacher_profile.name} starts at "
            f"{format_time(cls.starts_at)}. Join from My Classes.",
            link=f"/student/classes/{cls.id}",
            sms=sms,
        )
