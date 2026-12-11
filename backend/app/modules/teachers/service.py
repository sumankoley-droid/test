from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound, PermissionDenied, RuleViolation
from app.core.pagination import PageParams, paginate
from app.core.storage import save_private_file
from app.modules.teachers.models import (
    DocumentKind,
    TeacherDocument,
    TeacherProfile,
    TeacherStatus,
    TeacherSubject,
    TeachingMode,
)
from app.modules.teachers.schemas import TeacherProfileUpdate, TeacherSearch
from app.modules.users.models import User

MAX_DOCUMENTS = 10


def get_profile_for_user(db: Session, user: User) -> TeacherProfile:
    profile = db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
    if profile is None:
        raise NotFound("Teacher profile not found")
    return profile


def get_bookable_teacher(db: Session, teacher_id: int) -> TeacherProfile:
    """An approved teacher whose account is active; anyone else is reported as not found."""
    profile = db.get(TeacherProfile, teacher_id)
    if profile is None or profile.status != TeacherStatus.APPROVED or not profile.user.is_active:
        raise NotFound("Teacher not found")
    return profile


def update_own_profile(db: Session, user: User, data: TeacherProfileUpdate) -> TeacherProfile:
    profile = get_profile_for_user(db, user)
    if profile.status == TeacherStatus.SUSPENDED:
        raise PermissionDenied("A suspended profile cannot be edited")

    for field, value in data.model_dump(exclude={"subjects"}).items():
        setattr(profile, field, value)
    _replace_subjects(profile, data.subjects)

    # Section 3: a rejected teacher edits the profile and it returns to Pending.
    if profile.status == TeacherStatus.REJECTED:
        profile.status = TeacherStatus.PENDING
    db.commit()
    return profile


def _replace_subjects(profile: TeacherProfile, names: list[str]) -> None:
    wanted: dict[str, str] = {}
    for name in names:
        wanted.setdefault(name.lower(), name)
    # Reuse existing rows so the (teacher, subject) unique key never collides mid-flush.
    existing = {s.subject.lower(): s for s in profile.subjects}
    profile.subjects = [
        existing.get(key) or TeacherSubject(subject=name) for key, name in wanted.items()
    ]


def add_document(
    db: Session, user: User, kind: DocumentKind, upload: UploadFile
) -> TeacherDocument:
    profile = get_profile_for_user(db, user)
    if len(profile.documents) >= MAX_DOCUMENTS:
        raise RuleViolation(f"You can upload at most {MAX_DOCUMENTS} documents")
    stored_path = save_private_file(upload, f"teacher-documents/{profile.id}")
    document = TeacherDocument(
        kind=kind,
        original_name=(upload.filename or "document")[:255],
        stored_path=stored_path,
    )
    profile.documents.append(document)
    db.commit()
    return document


def search(
    db: Session, filters: TeacherSearch, params: PageParams
) -> tuple[list[TeacherProfile], int]:
    """Public tutor search (Section 4). Only approved, active teachers are ever returned."""
    stmt = (
        select(TeacherProfile)
        .join(TeacherProfile.user)
        .where(TeacherProfile.status == TeacherStatus.APPROVED, User.is_active.is_(True))
    )
    if filters.subject:
        teaches_subject = select(TeacherSubject.teacher_profile_id).where(
            func.lower(TeacherSubject.subject) == filters.subject.strip().lower()
        )
        stmt = stmt.where(TeacherProfile.id.in_(teaches_subject))
    if filters.city:
        stmt = stmt.where(func.lower(TeacherProfile.city) == filters.city.strip().lower())
    if filters.mode in (TeachingMode.ONLINE, TeachingMode.OFFLINE):
        stmt = stmt.where(TeacherProfile.mode.in_([filters.mode, TeachingMode.BOTH]))
    elif filters.mode == TeachingMode.BOTH:
        stmt = stmt.where(TeacherProfile.mode == TeachingMode.BOTH)
    if filters.min_fee is not None:
        stmt = stmt.where(TeacherProfile.monthly_fee >= filters.min_fee)
    if filters.max_fee is not None:
        stmt = stmt.where(TeacherProfile.monthly_fee <= filters.max_fee)
    if filters.min_rating is not None:
        stmt = stmt.where(TeacherProfile.rating_avg >= filters.min_rating)
    if filters.q:
        stmt = stmt.where(User.name.contains(filters.q.strip(), autoescape=True))

    order = {
        "rating": (TeacherProfile.rating_avg.desc(), TeacherProfile.rating_count.desc()),
        "fee_low": (TeacherProfile.monthly_fee.asc(),),
        "fee_high": (TeacherProfile.monthly_fee.desc(),),
        "newest": (TeacherProfile.id.desc(),),
    }[filters.sort]
    return paginate(db, stmt.order_by(*order, TeacherProfile.id.desc()), params)
