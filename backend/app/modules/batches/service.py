from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, RuleViolation
from app.modules.batches.models import StudentBatch, StudentBatchMember
from app.modules.batches.schemas import Audience, BatchRead, BatchWrite, StudentSummary
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.service import student_ids_for_teacher
from app.modules.teachers import service as teachers_service
from app.modules.users.models import User

# Who counts as "one of my students" for batches: accepted or completed bookings.
BATCH_STATUSES = (BookingStatus.ACCEPTED, BookingStatus.COMPLETED)


def to_read(batch: StudentBatch) -> BatchRead:
    return BatchRead(
        id=batch.id,
        name=batch.name,
        students=[
            StudentSummary(id=m.student.id, name=m.student.name, email=m.student.email)
            for m in batch.members
        ],
    )


def list_batches(db: Session, teacher: User) -> list[StudentBatch]:
    profile = teachers_service.get_profile_for_user(db, teacher)
    stmt = select(StudentBatch).where(StudentBatch.teacher_profile_id == profile.id)
    return list(db.scalars(stmt.order_by(StudentBatch.name)))


def create_batch(db: Session, teacher: User, data: BatchWrite) -> StudentBatch:
    profile = teachers_service.get_profile_for_user(db, teacher)
    _check_name_free(db, profile.id, data.name)
    batch = StudentBatch(teacher_profile_id=profile.id, name=data.name)
    _set_members(db, batch, profile.id, data.student_ids)
    db.add(batch)
    db.commit()
    return batch


def update_batch(db: Session, teacher: User, batch_id: int, data: BatchWrite) -> StudentBatch:
    batch = _get_own(db, teacher, batch_id)
    if data.name != batch.name:
        _check_name_free(db, batch.teacher_profile_id, data.name)
        batch.name = data.name
    _set_members(db, batch, batch.teacher_profile_id, data.student_ids)
    db.commit()
    return batch


def delete_batch(db: Session, teacher: User, batch_id: int) -> None:
    db.delete(_get_own(db, teacher, batch_id))
    db.commit()


def resolve_audience(
    db: Session,
    teacher_profile_id: int,
    audience: Audience,
    statuses: tuple[BookingStatus, ...] = BATCH_STATUSES,
) -> list[int]:
    """Turn an Audience into student IDs. Every student must have a booking with this teacher
    in one of `statuses` (e.g. Accepted only, for class invitations)."""
    eligible = student_ids_for_teacher(db, teacher_profile_id, statuses)
    if audience.all_students:
        chosen = set(eligible)
    else:
        chosen = set(audience.student_ids)
        if audience.batch_ids:
            batches = db.scalars(
                select(StudentBatch).where(
                    StudentBatch.id.in_(audience.batch_ids),
                    StudentBatch.teacher_profile_id == teacher_profile_id,
                )
            ).all()
            if len(batches) != len(set(audience.batch_ids)):
                raise NotFound("Batch not found")
            for batch in batches:
                # Batch members whose booking has since ended are skipped, not rejected.
                chosen |= {m.student_id for m in batch.members if m.student_id in eligible}
        not_eligible = chosen - eligible
        if not_eligible:
            raise RuleViolation(
                "Some chosen students do not have an active booking with you",
                code="not_your_student",
            )
    if not chosen:
        raise RuleViolation("Choose at least one student", code="no_students")
    return sorted(chosen)


def _set_members(
    db: Session, batch: StudentBatch, teacher_profile_id: int, student_ids: list[int]
) -> None:
    wanted = set(student_ids)
    eligible = student_ids_for_teacher(db, teacher_profile_id, BATCH_STATUSES)
    if wanted - eligible:
        raise RuleViolation(
            "A batch can only include students with an accepted or completed booking",
            code="not_your_student",
        )
    existing = {m.student_id: m for m in batch.members}
    batch.members = [
        existing.get(sid) or StudentBatchMember(student_id=sid) for sid in sorted(wanted)
    ]


def _check_name_free(db: Session, teacher_profile_id: int, name: str) -> None:
    taken = db.scalar(
        select(StudentBatch.id).where(
            StudentBatch.teacher_profile_id == teacher_profile_id, StudentBatch.name == name
        )
    )
    if taken:
        raise Conflict("You already have a batch with this name")


def _get_own(db: Session, teacher: User, batch_id: int) -> StudentBatch:
    profile = teachers_service.get_profile_for_user(db, teacher)
    batch = db.get(StudentBatch, batch_id)
    if batch is None or batch.teacher_profile_id != profile.id:
        raise NotFound("Batch not found")
    return batch
