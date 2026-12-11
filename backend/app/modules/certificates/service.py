"""Issuing, listing, verifying and revoking certificates, plus templates and teacher signatures
(Section 15)."""

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from pydantic import ValidationError
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.core.exceptions import Conflict, NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.core.storage import resolve_private_file, save_private_file
from app.modules.admin.platform_settings import get_setting
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.certificates.models import (
    Certificate,
    CertificateStatus,
    CertificateTemplate,
    CertificateType,
)
from app.modules.certificates.pdf import CertificateArt, render_certificate
from app.modules.certificates.schemas import (
    CertificateIssue,
    CertificateRead,
    TemplateLayout,
    TemplateRead,
    TemplateWrite,
    VerificationResult,
)
from app.modules.classes.models import ClassStatus, LiveClass
from app.modules.exams.models import AttemptStatus, Exam, ExamAttempt
from app.modules.notifications.service import notify
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole

TYPE_LABELS = {
    CertificateType.COURSE_COMPLETION: "Course Completion",
    CertificateType.TEST_ACHIEVEMENT: "Test Achievement",
    CertificateType.MERIT: "Merit",
    CertificateType.PARTICIPATION: "Participation",
}
IMAGE_TYPES = {"image/png", "image/jpeg"}
TEMPLATE_IMAGE_KINDS = ("background", "logo", "signature")
# A teacher's students, for manual issue: accepted or completed bookings.
STUDENT_STATUSES = (BookingStatus.ACCEPTED, BookingStatus.COMPLETED)


# --- Small helpers ---


def verification_url(number: str) -> str:
    return f"{settings.public_app_url.rstrip('/')}/verify-certificate/{number}"


def local_date(value: datetime) -> date:
    """A stored naive-UTC timestamp as a calendar date in the platform's time zone."""
    return value.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo(settings.app_timezone)).date()


def grade_for(percent: Decimal) -> str:
    for minimum, grade in ((90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D")):
        if percent >= minimum:
            return grade
    return "E"


def _plain(value: Decimal) -> str:
    """Decimal('42.50') -> '42.5', Decimal('40.00') -> '40'."""
    return format(value.normalize(), "f")


def score_summary(score: Decimal, total: Decimal | None) -> tuple[str, Decimal | None]:
    """('42.5 / 50 (85%)', Decimal(85)) — the percentage is None when there are no total marks."""
    if not total:
        return _plain(score), None
    percent = score * 100 / total
    return f"{_plain(score)} / {_plain(total)} ({percent:.0f}%)", percent


def _number_prefix(db: Session) -> str:
    raw = str(get_setting(db, "certificates.number_prefix") or "")
    return re.sub(r"[^A-Z0-9]", "", raw.upper())[:8] or "TH"


def to_read(cert: Certificate) -> CertificateRead:
    return CertificateRead(
        id=cert.id,
        number=cert.number,
        type=cert.type,
        title=cert.title,
        student_id=cert.student_id,
        student_name=cert.student.name,
        teacher_name=cert.teacher_profile.name if cert.teacher_profile else None,
        booking_id=cert.booking_id,
        exam_id=cert.exam_id,
        score_text=cert.score_text,
        grade=cert.grade,
        rank=cert.rank,
        period_start=cert.period_start,
        period_end=cert.period_end,
        issued_at=cert.issued_at,
        status=cert.status,
        revoked_at=cert.revoked_at,
        revoke_reason=cert.revoke_reason,
        verify_url=verification_url(cert.number),
    )


def _existing(
    db: Session,
    student_id: int,
    type_: CertificateType,
    *,
    booking_id: int | None = None,
    exam_id: int | None = None,
) -> Certificate | None:
    stmt = select(Certificate).where(
        Certificate.student_id == student_id, Certificate.type == type_
    )
    if booking_id is not None:
        stmt = stmt.where(Certificate.booking_id == booking_id)
    if exam_id is not None:
        stmt = stmt.where(Certificate.exam_id == exam_id)
    return db.scalars(stmt.limit(1)).first()


def _active_template(db: Session, type_: CertificateType) -> CertificateTemplate | None:
    stmt = select(CertificateTemplate).where(
        CertificateTemplate.type == type_, CertificateTemplate.is_active.is_(True)
    )
    return db.scalars(stmt.order_by(CertificateTemplate.id.desc()).limit(1)).first()


def _create(
    db: Session,
    *,
    student_id: int,
    type_: CertificateType,
    title: str,
    teacher_profile_id: int | None,
    booking_id: int | None = None,
    exam_id: int | None = None,
    score_text: str | None = None,
    grade: str | None = None,
    rank: int | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    issued_by_id: int | None = None,
) -> Certificate:
    """Add a certificate to the session, number it and notify the student. Does not commit."""
    template = _active_template(db, type_)
    cert = Certificate(
        number=f"TMP-{uuid.uuid4().hex[:24]}",  # replaced below once the row has an id
        student_id=student_id,
        type=type_,
        template_id=template.id if template else None,
        teacher_profile_id=teacher_profile_id,
        booking_id=booking_id,
        exam_id=exam_id,
        title=title[:255],
        score_text=score_text,
        grade=grade,
        rank=rank,
        period_start=period_start,
        period_end=period_end,
        issued_at=utcnow(),
        issued_by_id=issued_by_id,
    )
    db.add(cert)
    db.flush()
    # The id makes the number unique without a counter table: TH-2026-000123.
    cert.number = f"{_number_prefix(db)}-{local_date(cert.issued_at).year}-{cert.id:06d}"
    notify(
        db,
        student_id,
        "Certificate issued",
        f"Your {TYPE_LABELS[type_]} certificate for {title} is ready to download.",
        link="/student/certificates",
    )
    return cert


# --- Automatic issue (called by hooks.py inside the caller's transaction) ---


def attendance_percent(db: Session, booking: Booking) -> Decimal | None:
    """(present + late) / (classes held - excused) for this booking's teacher and student,
    between acceptance and completion. None when no classes were held."""
    start = booking.responded_at or booking.created_at
    end = booking.completed_at or utcnow()
    rows = db.execute(
        select(AttendanceRecord.status, func.count(AttendanceRecord.id))
        .join(LiveClass, LiveClass.id == AttendanceRecord.class_id)
        .where(
            LiveClass.teacher_profile_id == booking.teacher_profile_id,
            AttendanceRecord.student_id == booking.student_id,
            LiveClass.starts_at >= start,
            LiveClass.starts_at <= end,
            LiveClass.status != ClassStatus.CANCELLED,
        )
        .group_by(AttendanceRecord.status)
    ).all()
    counts = {status: count for status, count in rows}
    attended = counts.get(AttendanceStatus.PRESENT, 0) + counts.get(AttendanceStatus.LATE, 0)
    held = attended + counts.get(AttendanceStatus.ABSENT, 0)  # excused classes do not count
    if held == 0:
        return None
    return Decimal(attended * 100) / Decimal(held)


def issue_for_booking(db: Session, booking: Booking) -> Certificate | None:
    """Course Completion certificate for a completed tuition, once, if attendance allows."""
    if booking.status != BookingStatus.COMPLETED:
        return None
    if _existing(db, booking.student_id, CertificateType.COURSE_COMPLETION, booking_id=booking.id):
        return None
    minimum = Decimal(str(get_setting(db, "certificates.completion_min_attendance_percent") or 0))
    if minimum > 0:
        percent = attendance_percent(db, booking)
        if percent is not None and percent < minimum:
            return None
    title = f"{booking.subject} tuition" + (
        f" ({booking.class_level})" if booking.class_level else ""
    )
    return _create(
        db,
        student_id=booking.student_id,
        type_=CertificateType.COURSE_COMPLETION,
        title=title,
        teacher_profile_id=booking.teacher_profile_id,
        booking_id=booking.id,
        period_start=booking.start_date,
        period_end=local_date(booking.completed_at) if booking.completed_at else None,
    )


def issue_for_exam(db: Session, exam: Exam) -> list[Certificate]:
    """Test Achievement certificates for every student who passed, and Merit certificates for
    the top three (by best evaluated score; earlier submission wins a tie). A merit certificate
    also requires a pass, so a failing score never earns one."""
    attempts = db.scalars(
        select(ExamAttempt).where(
            ExamAttempt.exam_id == exam.id,
            ExamAttempt.status == AttemptStatus.EVALUATED,
            ExamAttempt.score.is_not(None),
        )
    ).all()

    def order(attempt: ExamAttempt) -> tuple:
        return (-attempt.score, attempt.submitted_at or datetime.max, attempt.id)

    best: dict[int, ExamAttempt] = {}
    for attempt in sorted(attempts, key=order):
        best.setdefault(attempt.student_id, attempt)
    ranking = sorted(best.values(), key=order)

    minimum = Decimal(str(get_setting(db, "certificates.achievement_min_percent") or 0))
    issued: list[Certificate] = []
    for position, attempt in enumerate(ranking, start=1):
        score_text, percent = score_summary(attempt.score, exam.total_marks)
        if minimum > 0 and percent is not None:
            passed = percent >= minimum
        else:
            passed = attempt.score >= exam.pass_marks
        if not passed:
            continue
        grade = grade_for(percent) if percent is not None else None
        common = {
            "student_id": attempt.student_id,
            "title": exam.title,
            "teacher_profile_id": exam.teacher_profile_id,
            "exam_id": exam.id,
            "score_text": score_text,
            "grade": grade,
        }
        if not _existing(db, attempt.student_id, CertificateType.TEST_ACHIEVEMENT, exam_id=exam.id):
            issued.append(_create(db, type_=CertificateType.TEST_ACHIEVEMENT, **common))
        if position <= 3 and not _existing(
            db, attempt.student_id, CertificateType.MERIT, exam_id=exam.id
        ):
            issued.append(_create(db, type_=CertificateType.MERIT, rank=position, **common))
    return issued


# --- Manual issue (Section 15.5) ---


def issue_manually(db: Session, actor: User, data: CertificateIssue) -> Certificate:
    teacher_profile: TeacherProfile | None = None
    if actor.role == UserRole.TEACHER:
        teacher_profile = teachers_service.get_profile_for_user(db, actor)
        own_students = set(
            db.scalars(
                select(Booking.student_id).where(
                    Booking.teacher_profile_id == teacher_profile.id,
                    Booking.status.in_(STUDENT_STATUSES),
                )
            )
        )
        if data.student_id not in own_students:
            raise RuleViolation(
                "You can only issue certificates to your own students", code="not_your_student"
            )

    student = db.get(User, data.student_id)
    if student is None or student.role != UserRole.STUDENT:
        raise NotFound("Student not found")

    title = (data.title or "").strip() or None
    teacher_profile_id = teacher_profile.id if teacher_profile else None
    period_start, period_end = data.period_start, data.period_end

    if data.booking_id is not None:
        booking = db.get(Booking, data.booking_id)
        if booking is None or booking.student_id != student.id:
            raise NotFound("Booking not found")
        if teacher_profile and booking.teacher_profile_id != teacher_profile.id:
            raise NotFound("Booking not found")
        if (
            data.type == CertificateType.COURSE_COMPLETION
            and booking.status != BookingStatus.COMPLETED
        ):
            raise RuleViolation("A Course Completion certificate needs a completed booking")
        teacher_profile_id = booking.teacher_profile_id
        title = title or f"{booking.subject} tuition"
        period_start = period_start or booking.start_date
        if period_end is None and booking.completed_at:
            period_end = local_date(booking.completed_at)

    if data.exam_id is not None:
        exam = db.get(Exam, data.exam_id)
        if exam is None or (teacher_profile and exam.teacher_profile_id != teacher_profile.id):
            raise NotFound("Test not found")
        teacher_profile_id = exam.teacher_profile_id
        title = title or exam.title

    if not title:
        raise RuleViolation("Give the certificate a title")

    if data.booking_id is not None or data.exam_id is not None:
        duplicate = _existing(
            db, student.id, data.type, booking_id=data.booking_id, exam_id=data.exam_id
        )
    else:
        duplicate = db.scalars(
            select(Certificate).where(
                Certificate.student_id == student.id,
                Certificate.type == data.type,
                func.lower(Certificate.title) == title.lower(),
                Certificate.status == CertificateStatus.VALID,
            )
        ).first()
    if duplicate:
        raise Conflict(
            f"{student.name} already has this certificate ({duplicate.number})",
            code="already_issued",
        )

    cert = _create(
        db,
        student_id=student.id,
        type_=data.type,
        title=title,
        teacher_profile_id=teacher_profile_id,
        booking_id=data.booking_id,
        exam_id=data.exam_id,
        score_text=data.score_text,
        grade=data.grade,
        rank=data.rank if data.type == CertificateType.MERIT else None,
        period_start=period_start,
        period_end=period_end,
        issued_by_id=actor.id,
    )
    try:
        db.commit()
    except IntegrityError:  # a second request raced past the duplicate check
        db.rollback()
        raise Conflict("This certificate has already been issued", code="already_issued") from None
    return cert


# --- Reading ---


def list_for_student(
    db: Session, student: User, params: PageParams
) -> tuple[list[Certificate], int]:
    stmt = select(Certificate).where(Certificate.student_id == student.id)
    return paginate(db, stmt.order_by(Certificate.id.desc()), params)


def list_for_teacher(
    db: Session, teacher: User, params: PageParams
) -> tuple[list[Certificate], int]:
    profile = teachers_service.get_profile_for_user(db, teacher)
    stmt = select(Certificate).where(Certificate.teacher_profile_id == profile.id)
    return paginate(db, stmt.order_by(Certificate.id.desc()), params)


def list_all(
    db: Session,
    params: PageParams,
    *,
    status: CertificateStatus | None = None,
    type_: CertificateType | None = None,
    q: str | None = None,
) -> tuple[list[Certificate], int]:
    stmt = select(Certificate).join(Certificate.student)
    if status:
        stmt = stmt.where(Certificate.status == status)
    if type_:
        stmt = stmt.where(Certificate.type == type_)
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(
            or_(
                Certificate.number.contains(term.upper(), autoescape=True),
                User.name.contains(term, autoescape=True),
                User.email.contains(term.lower(), autoescape=True),
                Certificate.title.contains(term, autoescape=True),
            )
        )
    return paginate(db, stmt.order_by(Certificate.id.desc()), params)


def get_for_viewer(db: Session, viewer: User, certificate_id: int) -> Certificate:
    cert = db.get(Certificate, certificate_id)
    if cert is None:
        raise NotFound("Certificate not found")
    if viewer.role == UserRole.ADMIN:
        return cert
    if viewer.role == UserRole.STUDENT and cert.student_id == viewer.id:
        return cert
    if viewer.role == UserRole.TEACHER:
        profile = teachers_service.get_profile_for_user(db, viewer)
        if cert.teacher_profile_id == profile.id:
            return cert
    raise NotFound("Certificate not found")


def verify(db: Session, number: str) -> VerificationResult:
    cert = db.scalars(
        select(Certificate).where(Certificate.number == number.strip().upper())
    ).first()
    if cert is None or cert.number.startswith("TMP-"):
        raise NotFound("No certificate has this number", code="unknown_certificate")
    return VerificationResult(
        number=cert.number,
        status=cert.status,
        valid=cert.status == CertificateStatus.VALID,
        type=cert.type,
        student_name=cert.student.name,
        title=cert.title,
        issued_on=local_date(cert.issued_at),
        revoked_on=local_date(cert.revoked_at) if cert.revoked_at else None,
    )


def revoke(db: Session, admin: User, certificate_id: int, reason: str) -> Certificate:
    cert = db.get(Certificate, certificate_id)
    if cert is None:
        raise NotFound("Certificate not found")
    if cert.status == CertificateStatus.REVOKED:
        raise RuleViolation("This certificate is already revoked", code="already_revoked")
    cert.status = CertificateStatus.REVOKED
    cert.revoked_at = utcnow()
    cert.revoked_by_id = admin.id
    cert.revoke_reason = reason
    notify(
        db,
        cert.student_id,
        "Certificate revoked",
        f"Certificate {cert.number} ({cert.title}) was revoked: {reason}",
        link="/student/certificates",
    )
    db.commit()
    return cert


# --- PDFs ---


def _file_or_none(relative: str | None) -> Path | None:
    if not relative:
        return None
    try:
        return resolve_private_file(relative)
    except NotFound:
        return None


def _layout(template: CertificateTemplate | None) -> TemplateLayout:
    if template is None:
        return TemplateLayout()
    try:
        return TemplateLayout.model_validate(template.layout or {})
    except ValidationError:
        return TemplateLayout()


def _art_template(art: CertificateArt, template: CertificateTemplate | None) -> CertificateArt:
    art.layout = _layout(template)
    if template is not None:
        art.background = _file_or_none(template.background_path)
        art.logo = _file_or_none(template.logo_path)
        art.authorised_signature = _file_or_none(template.signature_path)
    return art


def certificate_pdf(db: Session, cert: Certificate) -> bytes:
    template = db.get(CertificateTemplate, cert.template_id) if cert.template_id else None
    template = template or _active_template(db, cert.type)
    teacher = cert.teacher_profile
    art = CertificateArt(
        number=cert.number,
        type=cert.type,
        title=cert.title,
        student_name=cert.student.name,
        issued_on=local_date(cert.issued_at),
        verify_url=verification_url(cert.number),
        teacher_name=teacher.name if teacher else None,
        teacher_signature=_file_or_none(teacher.signature_path) if teacher else None,
        score_text=cert.score_text,
        grade=cert.grade,
        rank=cert.rank,
        period_start=cert.period_start,
        period_end=cert.period_end,
        revoked=cert.status == CertificateStatus.REVOKED,
    )
    return render_certificate(_art_template(art, template))


def template_preview_pdf(db: Session, template_id: int) -> bytes:
    template = _get_template(db, template_id)
    today = local_date(utcnow())
    sample_titles = {
        CertificateType.COURSE_COMPLETION: "Maths tuition (Class 10 CBSE)",
        CertificateType.TEST_ACHIEVEMENT: "Algebra unit test",
        CertificateType.MERIT: "Algebra unit test",
        CertificateType.PARTICIPATION: "Science workshop",
    }
    test_types = (CertificateType.TEST_ACHIEVEMENT, CertificateType.MERIT)
    number = f"{_number_prefix(db)}-{today.year}-000000"
    art = CertificateArt(
        number=number,
        type=template.type,
        title=sample_titles[template.type],
        student_name="Student Name",
        issued_on=today,
        verify_url=verification_url(number),
        teacher_name="Teacher Name",
        score_text="45 / 50 (90%)" if template.type in test_types else None,
        grade="A+" if template.type in test_types else None,
        rank=1 if template.type == CertificateType.MERIT else None,
        period_start=date(today.year, 1, 1)
        if template.type == CertificateType.COURSE_COMPLETION
        else None,
        period_end=today if template.type == CertificateType.COURSE_COMPLETION else None,
    )
    return render_certificate(_art_template(art, template))


# --- Teacher signature (stored on the teacher's profile) ---


def _check_image(upload: UploadFile) -> None:
    if upload.content_type not in IMAGE_TYPES:
        raise RuleViolation("Upload a PNG or JPEG image")


def _delete_file(relative: str | None) -> None:
    path = _file_or_none(relative)
    if path is not None:
        path.unlink(missing_ok=True)


def has_signature(db: Session, teacher: User) -> bool:
    profile = teachers_service.get_profile_for_user(db, teacher)
    return _file_or_none(profile.signature_path) is not None


def upload_signature(db: Session, teacher: User, upload: UploadFile) -> None:
    profile = teachers_service.get_profile_for_user(db, teacher)
    _check_image(upload)
    new_path = save_private_file(upload, f"teacher-signatures/{profile.id}")
    old_path, profile.signature_path = profile.signature_path, new_path
    db.commit()
    _delete_file(old_path)  # only after the new path is saved


def remove_signature(db: Session, teacher: User) -> None:
    profile = teachers_service.get_profile_for_user(db, teacher)
    old_path, profile.signature_path = profile.signature_path, None
    db.commit()
    _delete_file(old_path)


def signature_file(db: Session, teacher: User) -> Path:
    profile = teachers_service.get_profile_for_user(db, teacher)
    path = _file_or_none(profile.signature_path)
    if path is None:
        raise NotFound("No signature uploaded")
    return path


# --- Templates (admin) ---


def to_template_read(template: CertificateTemplate) -> TemplateRead:
    return TemplateRead(
        id=template.id,
        type=template.type,
        name=template.name,
        layout=_layout(template),
        is_active=template.is_active,
        has_background=bool(template.background_path),
        has_logo=bool(template.logo_path),
        has_signature=bool(template.signature_path),
        created_at=template.created_at,
    )


def list_templates(db: Session) -> list[CertificateTemplate]:
    stmt = select(CertificateTemplate).order_by(CertificateTemplate.type, CertificateTemplate.id)
    return list(db.scalars(stmt))


def _get_template(db: Session, template_id: int) -> CertificateTemplate:
    template = db.get(CertificateTemplate, template_id)
    if template is None:
        raise NotFound("Template not found")
    return template


def _deactivate_others(db: Session, template: CertificateTemplate) -> None:
    """One active template per type: activating this one switches the others off."""
    if template.is_active:
        db.execute(
            update(CertificateTemplate)
            .where(
                CertificateTemplate.type == template.type,
                CertificateTemplate.id != template.id,
                CertificateTemplate.is_active.is_(True),
            )
            .values(is_active=False)
        )


def create_template(db: Session, data: TemplateWrite) -> CertificateTemplate:
    template = CertificateTemplate(
        type=data.type, name=data.name, layout=data.layout.model_dump(), is_active=data.is_active
    )
    db.add(template)
    db.flush()
    _deactivate_others(db, template)
    db.commit()
    return template


def update_template(db: Session, template_id: int, data: TemplateWrite) -> CertificateTemplate:
    template = _get_template(db, template_id)
    template.type = data.type
    template.name = data.name
    template.layout = data.layout.model_dump()
    template.is_active = data.is_active
    db.flush()
    _deactivate_others(db, template)
    db.commit()
    db.refresh(template)
    return template


def delete_template(db: Session, template_id: int) -> None:
    template = _get_template(db, template_id)
    files = [template.background_path, template.logo_path, template.signature_path]
    # Certificates keep working without it: they fall back to the active template or the default.
    db.execute(
        update(Certificate).where(Certificate.template_id == template.id).values(template_id=None)
    )
    db.delete(template)
    db.commit()
    for relative in files:
        _delete_file(relative)


def _check_kind(kind: str) -> str:
    if kind not in TEMPLATE_IMAGE_KINDS:
        raise NotFound("Unknown image")
    return f"{kind}_path"


def upload_template_image(
    db: Session, template_id: int, kind: str, upload: UploadFile
) -> CertificateTemplate:
    template = _get_template(db, template_id)
    attribute = _check_kind(kind)
    _check_image(upload)
    new_path = save_private_file(upload, f"certificate-templates/{template.id}")
    old_path = getattr(template, attribute)
    setattr(template, attribute, new_path)
    db.commit()
    _delete_file(old_path)
    return template


def remove_template_image(db: Session, template_id: int, kind: str) -> CertificateTemplate:
    template = _get_template(db, template_id)
    attribute = _check_kind(kind)
    old_path = getattr(template, attribute)
    setattr(template, attribute, None)
    db.commit()
    _delete_file(old_path)
    return template


def template_image_file(db: Session, template_id: int, kind: str) -> Path:
    template = _get_template(db, template_id)
    path = _file_or_none(getattr(template, _check_kind(kind)))
    if path is None:
        raise NotFound("No image uploaded")
    return path
