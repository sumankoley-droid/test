"""Question bank and test management for teachers (Section 6.1), and admin oversight (Section 2).

Taking a test and grading it live in attempts.py; results and analysis in results.py.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from sqlalchemy import ColumnElement, and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import Conflict, NotFound, PermissionDenied, RuleViolation
from app.core.pagination import PageParams, paginate
from app.core.storage import resolve_private_file, save_private_file
from app.modules.batches.schemas import Audience
from app.modules.batches.service import resolve_audience
from app.modules.exams.models import (
    AttemptStatus,
    Exam,
    ExamAssignment,
    ExamAttempt,
    ExamQuestion,
    ExamStatus,
    Question,
    QuestionOption,
    QuestionType,
    ResultRelease,
    SubmitReason,
)
from app.modules.exams.schemas import (
    AdminExamRow,
    AssignedStudent,
    ExamDetail,
    ExamSettings,
    ExamSummary,
    ExamWrite,
    QuestionFacets,
    QuestionRead,
    QuestionWrite,
)
from app.modules.notifications.service import notify
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile, TeacherStatus
from app.modules.users.models import User, UserRole

STARTED_STATUSES = (ExamStatus.LIVE, ExamStatus.CLOSED, ExamStatus.RESULTS_PUBLISHED)
AWAITING_GRADING = (AttemptStatus.SUBMITTED, AttemptStatus.AUTO_SUBMITTED)
IMAGE_TYPES = {"image/png", "image/jpeg"}


# --- Time ---


def effective_status(exam: Exam, now: datetime) -> ExamStatus:
    """The status as of `now`. A published test moves Scheduled -> Live -> Closed with the
    clock; the stored status catches up when the test is next synced (attempts.sync_exam)."""
    if exam.status in (ExamStatus.DRAFT, ExamStatus.RESULTS_PUBLISHED):
        return exam.status
    if now >= exam.ends_at:
        return ExamStatus.CLOSED
    if now >= exam.starts_at:
        return ExamStatus.LIVE
    return ExamStatus.SCHEDULED


def has_started(exam: Exam, now: datetime) -> bool:
    return effective_status(exam, now) in STARTED_STATUSES


def local_time_text(value: datetime) -> str:
    """A stored (naive UTC) time as the users' local time, e.g. "20 Dec 2026, 05:00 PM"."""
    local = value.replace(tzinfo=UTC).astimezone(ZoneInfo(settings.app_timezone))
    return local.strftime("%d %b %Y, %I:%M %p")


def status_condition(status: ExamStatus, now: datetime) -> ColumnElement[bool]:
    """SQL filter matching effective_status(exam, now) == status."""
    stored = Exam.status
    if status == ExamStatus.SCHEDULED:
        return and_(stored == ExamStatus.SCHEDULED, Exam.starts_at > now)
    if status == ExamStatus.LIVE:
        return and_(
            stored.in_([ExamStatus.SCHEDULED, ExamStatus.LIVE]),
            Exam.starts_at <= now,
            Exam.ends_at > now,
        )
    if status == ExamStatus.CLOSED:
        return and_(
            stored.in_([ExamStatus.SCHEDULED, ExamStatus.LIVE, ExamStatus.CLOSED]),
            Exam.ends_at <= now,
        )
    return stored == status


# --- Teachers ---


def teacher_profile(db: Session, teacher: User) -> TeacherProfile:
    return teachers_service.get_profile_for_user(db, teacher)


def approved_profile(db: Session, teacher: User) -> TeacherProfile:
    """Only approved teachers create tests (Section 5)."""
    profile = teacher_profile(db, teacher)
    if profile.status != TeacherStatus.APPROVED:
        raise PermissionDenied(
            "Only verified teachers can create tests", code="teacher_not_approved"
        )
    return profile


# --- Question bank ---


def get_own_question(db: Session, profile_id: int, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None or question.teacher_profile_id != profile_id or question.is_archived:
        raise NotFound("Question not found")
    return question


def locked_question_ids(db: Session, question_ids: list[int], now: datetime) -> set[int]:
    """Questions in a test that has opened: they can no longer change (Section 5)."""
    if not question_ids:
        return set()
    stmt = (
        select(ExamQuestion.question_id)
        .join(Exam, Exam.id == ExamQuestion.exam_id)
        .where(
            ExamQuestion.question_id.in_(question_ids),
            or_(
                Exam.status.in_(STARTED_STATUSES),
                and_(Exam.status == ExamStatus.SCHEDULED, Exam.starts_at <= now),
            ),
        )
    )
    return set(db.scalars(stmt))


def question_reads(db: Session, questions: list[Question], now: datetime) -> list[QuestionRead]:
    ids = [q.id for q in questions]
    locked = locked_question_ids(db, ids, now)
    usage: dict[int, int] = {}
    if ids:
        rows = db.execute(
            select(ExamQuestion.question_id, func.count(ExamQuestion.id))
            .where(ExamQuestion.question_id.in_(ids))
            .group_by(ExamQuestion.question_id)
        )
        usage = {question_id: count for question_id, count in rows}
    reads = []
    for question in questions:
        read = QuestionRead.model_validate(question)
        read.used_in_tests = usage.get(question.id, 0)
        read.locked = question.id in locked
        reads.append(read)
    return reads


def list_questions(
    db: Session,
    teacher: User,
    params: PageParams,
    *,
    subject: str | None = None,
    chapter: str | None = None,
    question_type: QuestionType | None = None,
    q: str | None = None,
) -> tuple[list[Question], int]:
    profile = teacher_profile(db, teacher)
    stmt = select(Question).where(
        Question.teacher_profile_id == profile.id, Question.is_archived.is_(False)
    )
    if subject and subject.strip():
        stmt = stmt.where(func.lower(Question.subject) == subject.strip().lower())
    if chapter and chapter.strip():
        stmt = stmt.where(func.lower(Question.chapter) == chapter.strip().lower())
    if question_type:
        stmt = stmt.where(Question.type == question_type)
    if q and q.strip():
        stmt = stmt.where(Question.text.contains(q.strip(), autoescape=True))
    return paginate(db, stmt.order_by(Question.id.desc()), params)


def question_facets(db: Session, teacher: User, subject: str | None = None) -> QuestionFacets:
    """Subjects and chapters in the teacher's bank, for the filters."""
    profile = teacher_profile(db, teacher)
    mine = and_(Question.teacher_profile_id == profile.id, Question.is_archived.is_(False))
    subjects = set(db.scalars(select(Question.subject).where(mine).distinct()))
    chapter_stmt = select(Question.chapter).where(mine, Question.chapter.is_not(None))
    if subject and subject.strip():
        chapter_stmt = chapter_stmt.where(func.lower(Question.subject) == subject.strip().lower())
    chapters = {c for c in db.scalars(chapter_stmt.distinct()) if c}
    return QuestionFacets(
        subjects=sorted(subjects, key=str.casefold), chapters=sorted(chapters, key=str.casefold)
    )


def _apply_question(question: Question, data: QuestionWrite) -> None:
    question.subject = data.subject
    question.chapter = data.chapter
    question.type = data.type
    question.text = data.text
    question.marks = data.marks
    question.explanation = data.explanation
    question.accepted_answers = list(data.accepted_answers) or None
    question.options = [
        QuestionOption(text=option.text, is_correct=option.is_correct, position=position)
        for position, option in enumerate(data.options)
    ]


def create_question(db: Session, teacher: User, data: QuestionWrite) -> Question:
    profile = teacher_profile(db, teacher)
    question = Question(teacher_profile_id=profile.id)
    _apply_question(question, data)
    db.add(question)
    db.commit()
    return question


def create_questions(db: Session, teacher: User, items: list[QuestionWrite]) -> int:
    """Bulk upload: all rows are saved, or none."""
    profile = teacher_profile(db, teacher)
    for data in items:
        question = Question(teacher_profile_id=profile.id)
        _apply_question(question, data)
        db.add(question)
    db.commit()
    return len(items)


def _ensure_question_editable(db: Session, question: Question, now: datetime) -> None:
    if question.id in locked_question_ids(db, [question.id], now):
        raise RuleViolation(
            "This question is in a test that has opened, so it can no longer change. "
            "Duplicate it to make a new version.",
            code="question_locked",
        )


def update_question(
    db: Session, teacher: User, question_id: int, data: QuestionWrite, now: datetime
) -> Question:
    question = get_own_question(db, teacher_profile(db, teacher).id, question_id)
    _ensure_question_editable(db, question, now)
    _apply_question(question, data)
    db.commit()
    return question


def delete_question(db: Session, teacher: User, question_id: int) -> None:
    """Questions used by a test are archived (hidden from the bank), so the test keeps them."""
    question = get_own_question(db, teacher_profile(db, teacher).id, question_id)
    used = db.scalar(
        select(func.count(ExamQuestion.id)).where(ExamQuestion.question_id == question.id)
    )
    if used:
        question.is_archived = True
    else:
        db.delete(question)
    db.commit()


def duplicate_question(db: Session, teacher: User, question_id: int) -> Question:
    source = get_own_question(db, teacher_profile(db, teacher).id, question_id)
    copy = Question(
        teacher_profile_id=source.teacher_profile_id,
        subject=source.subject,
        chapter=source.chapter,
        type=source.type,
        text=source.text,
        image_path=source.image_path,
        marks=source.marks,
        explanation=source.explanation,
        accepted_answers=list(source.accepted_answers) if source.accepted_answers else None,
    )
    copy.options = [
        QuestionOption(text=o.text, is_correct=o.is_correct, position=o.position)
        for o in source.options
    ]
    db.add(copy)
    db.commit()
    return copy


def set_question_image(
    db: Session, teacher: User, question_id: int, upload: UploadFile, now: datetime
) -> Question:
    if upload.content_type not in IMAGE_TYPES:
        raise RuleViolation("Upload a PNG or JPEG image")
    question = get_own_question(db, teacher_profile(db, teacher).id, question_id)
    _ensure_question_editable(db, question, now)
    question.image_path = save_private_file(
        upload, f"question-images/{question.teacher_profile_id}"
    )
    db.commit()
    return question


def remove_question_image(db: Session, teacher: User, question_id: int, now: datetime) -> Question:
    question = get_own_question(db, teacher_profile(db, teacher).id, question_id)
    _ensure_question_editable(db, question, now)
    question.image_path = None
    db.commit()
    return question


def question_image_file(db: Session, user: User, question_id: int, now: datetime) -> Path:
    question = db.get(Question, question_id)
    if question is None or question.image_path is None or not _can_view(db, user, question, now):
        raise NotFound("Image not found")
    return resolve_private_file(question.image_path)


def _can_view(db: Session, user: User, question: Question, now: datetime) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.TEACHER:
        profile = db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        return profile is not None and profile.id == question.teacher_profile_id
    # A student sees a question's image only once a test they were given has opened.
    exams = db.scalars(
        select(Exam)
        .join(ExamQuestion, ExamQuestion.exam_id == Exam.id)
        .join(ExamAssignment, ExamAssignment.exam_id == Exam.id)
        .where(
            ExamQuestion.question_id == question.id,
            ExamAssignment.student_id == user.id,
            Exam.removed_at.is_(None),
        )
    )
    return any(has_started(exam, now) for exam in exams)


# --- Tests ---


def get_own_exam(db: Session, teacher: User, exam_id: int) -> Exam:
    profile = teacher_profile(db, teacher)
    exam = db.get(Exam, exam_id)
    if exam is None or exam.teacher_profile_id != profile.id:
        raise NotFound("Test not found")
    return exam


def ensure_not_removed(exam: Exam) -> None:
    if exam.removed_at is not None:
        raise RuleViolation("An admin removed this test", code="exam_removed")


def _ensure_exam_editable(exam: Exam, now: datetime) -> None:
    ensure_not_removed(exam)
    if effective_status(exam, now) not in (ExamStatus.DRAFT, ExamStatus.SCHEDULED):
        raise RuleViolation("A test cannot change once it has opened", code="exam_locked")


def exam_question_ids(db: Session, exam_id: int) -> list[int]:
    stmt = (
        select(ExamQuestion.question_id)
        .where(ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.position, ExamQuestion.id)
    )
    return list(db.scalars(stmt))


def exam_questions(db: Session, exam_id: int) -> list[Question]:
    stmt = (
        select(Question)
        .join(ExamQuestion, ExamQuestion.question_id == Question.id)
        .where(ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.position, ExamQuestion.id)
    )
    return list(db.scalars(stmt))


def assigned_student_ids(db: Session, exam_id: int) -> list[int]:
    return list(
        db.scalars(select(ExamAssignment.student_id).where(ExamAssignment.exam_id == exam_id))
    )


def _apply_settings(exam: Exam, data: ExamWrite) -> None:
    for field, value in data.model_dump().items():
        setattr(exam, field, value)


def create_exam(db: Session, teacher: User, data: ExamWrite) -> Exam:
    profile = approved_profile(db, teacher)
    exam = Exam(teacher_profile_id=profile.id, total_marks=Decimal("0"), status=ExamStatus.DRAFT)
    _apply_settings(exam, data)
    db.add(exam)
    db.commit()
    return exam


def update_exam(db: Session, teacher: User, exam_id: int, data: ExamWrite, now: datetime) -> Exam:
    exam = get_own_exam(db, teacher, exam_id)
    _ensure_exam_editable(exam, now)
    if exam.status != ExamStatus.DRAFT and data.ends_at <= now:
        raise RuleViolation("The end time must be in the future")
    _apply_settings(exam, data)
    if exam.status != ExamStatus.DRAFT and exam.pass_marks > exam.total_marks:
        raise RuleViolation("Pass marks cannot be more than the total marks")
    db.commit()
    return exam


def delete_exam(db: Session, teacher: User, exam_id: int, now: datetime) -> None:
    exam = get_own_exam(db, teacher, exam_id)
    attempts = db.scalar(select(func.count(ExamAttempt.id)).where(ExamAttempt.exam_id == exam.id))
    if attempts or has_started(exam, now):
        raise RuleViolation("A test that has opened cannot be deleted", code="exam_locked")
    for student_id in assigned_student_ids(db, exam.id):
        notify(db, student_id, "Test cancelled", f"{exam.title} was cancelled by your teacher.")
    db.execute(delete(ExamAssignment).where(ExamAssignment.exam_id == exam.id))
    db.execute(delete(ExamQuestion).where(ExamQuestion.exam_id == exam.id))
    db.delete(exam)
    db.commit()


def set_exam_questions(
    db: Session, teacher: User, exam_id: int, question_ids: list[int], now: datetime
) -> Exam:
    exam = get_own_exam(db, teacher, exam_id)
    _ensure_exam_editable(exam, now)
    if len(set(question_ids)) != len(question_ids):
        raise RuleViolation("A question can appear only once in a test")
    current = set(exam_question_ids(db, exam.id))
    found: dict[int, Question] = {}
    if question_ids:
        stmt = select(Question).where(
            Question.id.in_(question_ids), Question.teacher_profile_id == exam.teacher_profile_id
        )
        found = {q.id: q for q in db.scalars(stmt)}
    for question_id in question_ids:
        question = found.get(question_id)
        # An archived question may stay in a test that already had it, but not be added anew.
        if question is None or (question.is_archived and question_id not in current):
            raise NotFound("Question not found")
    if exam.status != ExamStatus.DRAFT and not question_ids:
        raise RuleViolation("A published test needs at least one question")

    db.execute(delete(ExamQuestion).where(ExamQuestion.exam_id == exam.id))
    for position, question_id in enumerate(question_ids):
        db.add(ExamQuestion(exam_id=exam.id, question_id=question_id, position=position))
    exam.total_marks = sum((found[qid].marks for qid in question_ids), Decimal("0"))
    if exam.status != ExamStatus.DRAFT and exam.pass_marks > exam.total_marks:
        raise RuleViolation("Pass marks would be more than the total marks; lower them first")
    db.commit()
    return exam


def assign_exam(db: Session, teacher: User, exam_id: int, audience: Audience, now: datetime) -> int:
    """Give the test to students (all of the teacher's students, chosen ones, or batches).
    The first assignment publishes a draft (Draft -> Scheduled). Returns how many are new."""
    exam = get_own_exam(db, teacher, exam_id)
    ensure_not_removed(exam)
    if effective_status(exam, now) not in (ExamStatus.DRAFT, ExamStatus.SCHEDULED, ExamStatus.LIVE):
        raise RuleViolation("This test has ended", code="exam_closed")
    if exam.status == ExamStatus.DRAFT:
        approved_profile(db, teacher)
        if not exam_question_ids(db, exam.id):
            raise RuleViolation("Add questions before publishing the test", code="no_questions")
        if exam.pass_marks > exam.total_marks:
            raise RuleViolation("Pass marks cannot be more than the total marks")
        if exam.ends_at <= now:
            raise RuleViolation("The end time has passed. Change the test window first.")

    chosen = resolve_audience(db, exam.teacher_profile_id, audience)
    already = set(assigned_student_ids(db, exam.id))
    new_ids = [student_id for student_id in chosen if student_id not in already]
    for student_id in new_ids:
        db.add(ExamAssignment(exam_id=exam.id, student_id=student_id))
        notify(
            db,
            student_id,
            "New test assigned",
            f"{exam.title} ({exam.subject}) is open from {local_time_text(exam.starts_at)} "
            f"to {local_time_text(exam.ends_at)}.",
            link=f"/student/tests/{exam.id}",
        )
    if exam.status == ExamStatus.DRAFT:
        exam.status = ExamStatus.SCHEDULED
        exam.status = effective_status(exam, now)
        exam.published_at = now
    db.commit()
    return len(new_ids)


def assigned_students(db: Session, teacher: User, exam_id: int) -> list[AssignedStudent]:
    exam = get_own_exam(db, teacher, exam_id)
    stmt = (
        select(User)
        .join(ExamAssignment, ExamAssignment.student_id == User.id)
        .where(ExamAssignment.exam_id == exam.id)
        .order_by(User.name)
    )
    return [AssignedStudent(id=u.id, name=u.name, email=u.email) for u in db.scalars(stmt)]


def set_question_paper(
    db: Session, teacher: User, exam_id: int, upload: UploadFile, now: datetime
) -> Exam:
    if upload.content_type != "application/pdf":
        raise RuleViolation("Upload the question paper as a PDF")
    exam = get_own_exam(db, teacher, exam_id)
    _ensure_exam_editable(exam, now)
    exam.question_paper_path = save_private_file(upload, f"question-papers/{exam.id}")
    exam.question_paper_name = (upload.filename or "question-paper.pdf")[:255]
    db.commit()
    return exam


def remove_question_paper(db: Session, teacher: User, exam_id: int, now: datetime) -> Exam:
    exam = get_own_exam(db, teacher, exam_id)
    _ensure_exam_editable(exam, now)
    exam.question_paper_path = None
    exam.question_paper_name = None
    db.commit()
    return exam


def question_paper_file(db: Session, user: User, exam_id: int, now: datetime) -> tuple[Path, str]:
    """Teacher and admin any time; assigned students once the test has opened."""
    exam = db.get(Exam, exam_id)
    if exam is None or exam.question_paper_path is None:
        raise NotFound("Question paper not found")
    allowed = user.role == UserRole.ADMIN
    if user.role == UserRole.TEACHER:
        profile = db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        allowed = profile is not None and profile.id == exam.teacher_profile_id
    elif user.role == UserRole.STUDENT:
        allowed = (
            exam.removed_at is None
            and has_started(exam, now)
            and user.id in assigned_student_ids(db, exam.id)
        )
    if not allowed:
        raise NotFound("Question paper not found")
    path = resolve_private_file(exam.question_paper_path)
    return path, exam.question_paper_name or "question-paper.pdf"


# --- Summaries ---


@dataclass
class ExamCounts:
    questions: int = 0
    assigned: int = 0
    attempts: int = 0
    pending: int = 0


def exam_counts(db: Session, exam_ids: list[int]) -> dict[int, ExamCounts]:
    counts = {exam_id: ExamCounts() for exam_id in exam_ids}
    if not exam_ids:
        return counts
    queries = {
        "questions": select(ExamQuestion.exam_id, func.count(ExamQuestion.id))
        .where(ExamQuestion.exam_id.in_(exam_ids))
        .group_by(ExamQuestion.exam_id),
        "assigned": select(ExamAssignment.exam_id, func.count(ExamAssignment.id))
        .where(ExamAssignment.exam_id.in_(exam_ids))
        .group_by(ExamAssignment.exam_id),
        "attempts": select(ExamAttempt.exam_id, func.count(ExamAttempt.id))
        .where(ExamAttempt.exam_id.in_(exam_ids))
        .group_by(ExamAttempt.exam_id),
        # Attempts closed by an admin's removal are never marked, so they are not "pending".
        "pending": select(ExamAttempt.exam_id, func.count(ExamAttempt.id))
        .where(
            ExamAttempt.exam_id.in_(exam_ids),
            ExamAttempt.status.in_(AWAITING_GRADING),
            or_(
                ExamAttempt.submit_reason.is_(None),
                ExamAttempt.submit_reason != SubmitReason.REMOVED,
            ),
        )
        .group_by(ExamAttempt.exam_id),
    }
    for name, stmt in queries.items():
        for exam_id, count in db.execute(stmt):
            setattr(counts[exam_id], name, count)
    return counts


_SETTINGS_FIELDS = tuple(ExamSettings.model_fields)


def summarize(exam: Exam, counts: ExamCounts, now: datetime) -> ExamSummary:
    return ExamSummary(
        **{field: getattr(exam, field) for field in _SETTINGS_FIELDS},
        id=exam.id,
        status=effective_status(exam, now),
        question_count=counts.questions,
        assigned_count=counts.assigned,
        attempt_count=counts.attempts,
        pending_evaluation=counts.pending,
        has_question_paper=exam.question_paper_path is not None,
        question_paper_name=exam.question_paper_name,
        removed=exam.removed_at is not None,
        removed_reason=exam.removed_reason,
        published_at=exam.published_at,
        results_published_at=exam.results_published_at,
        created_at=exam.created_at,
    )


def exam_detail(db: Session, exam: Exam, now: datetime) -> ExamDetail:
    counts = exam_counts(db, [exam.id])[exam.id]
    summary = summarize(exam, counts, now)
    active = exam.removed_at is None
    return ExamDetail(
        **summary.model_dump(),
        questions=question_reads(db, exam_questions(db, exam.id), now),
        editable=active and summary.status in (ExamStatus.DRAFT, ExamStatus.SCHEDULED),
        can_publish_results=active
        and exam.result_release == ResultRelease.ON_PUBLISH
        and summary.status == ExamStatus.CLOSED
        and counts.pending == 0,
    )


def list_exams(
    db: Session, teacher: User, params: PageParams, status: ExamStatus | None, now: datetime
) -> tuple[list[ExamSummary], int]:
    profile = teacher_profile(db, teacher)
    stmt = select(Exam).where(Exam.teacher_profile_id == profile.id)
    if status:
        stmt = stmt.where(status_condition(status, now))
    exams, total = paginate(db, stmt.order_by(Exam.id.desc()), params)
    counts = exam_counts(db, [e.id for e in exams])
    return [summarize(e, counts[e.id], now) for e in exams], total


# --- Admin ---


def _admin_rows(db: Session, exams: list[Exam], now: datetime) -> list[AdminExamRow]:
    ids = [e.id for e in exams]
    counts = exam_counts(db, ids)
    averages: dict[int, Decimal] = {}
    if ids:
        rows = db.execute(
            select(ExamAttempt.exam_id, func.avg(ExamAttempt.score))
            .where(ExamAttempt.exam_id.in_(ids), ExamAttempt.status == AttemptStatus.EVALUATED)
            .group_by(ExamAttempt.exam_id)
        )
        averages = {exam_id: avg for exam_id, avg in rows if avg is not None}
    result = []
    for exam in exams:
        profile = db.get(TeacherProfile, exam.teacher_profile_id)
        average = averages.get(exam.id)
        percentage = (
            round(float(average) / float(exam.total_marks) * 100, 1)
            if average is not None and exam.total_marks
            else None
        )
        summary = summarize(exam, counts[exam.id], now)
        result.append(
            AdminExamRow(
                **summary.model_dump(),
                teacher_id=exam.teacher_profile_id,
                teacher_name=profile.name if profile else "—",
                average_percentage=percentage,
            )
        )
    return result


def admin_list(
    db: Session,
    params: PageParams,
    now: datetime,
    *,
    status: ExamStatus | None = None,
    q: str | None = None,
    removed: bool | None = None,
) -> tuple[list[AdminExamRow], int]:
    stmt = (
        select(Exam)
        .join(TeacherProfile, TeacherProfile.id == Exam.teacher_profile_id)
        .join(User, User.id == TeacherProfile.user_id)
    )
    if status:
        stmt = stmt.where(status_condition(status, now))
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(
            or_(
                Exam.title.contains(term, autoescape=True),
                Exam.subject.contains(term, autoescape=True),
                User.name.contains(term, autoescape=True),
            )
        )
    if removed is True:
        stmt = stmt.where(Exam.removed_at.is_not(None))
    elif removed is False:
        stmt = stmt.where(Exam.removed_at.is_(None))
    exams, total = paginate(db, stmt.order_by(Exam.id.desc()), params)
    return _admin_rows(db, exams, now), total


def admin_get_exam(db: Session, exam_id: int) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise NotFound("Test not found")
    return exam


def remove_exam(db: Session, admin: User, exam_id: int, reason: str, now: datetime) -> AdminExamRow:
    """Take down an inappropriate test: hidden from students, open attempts closed."""
    exam = admin_get_exam(db, exam_id)
    if exam.removed_at is not None:
        raise Conflict("This test is already removed")
    exam.removed_at = now
    exam.removed_reason = reason
    exam.removed_by_id = admin.id
    open_attempts = db.scalars(
        select(ExamAttempt).where(
            ExamAttempt.exam_id == exam.id, ExamAttempt.status == AttemptStatus.IN_PROGRESS
        )
    )
    for attempt in open_attempts:
        attempt.status = AttemptStatus.AUTO_SUBMITTED
        attempt.submitted_at = now
        attempt.submit_reason = SubmitReason.REMOVED
    profile = db.get(TeacherProfile, exam.teacher_profile_id)
    if profile is not None:
        notify(
            db,
            profile.user_id,
            "Test removed by admin",
            f'Your test "{exam.title}" was removed: {reason}',
            link=f"/teacher/tests/{exam.id}",
        )
    db.commit()
    return _admin_rows(db, [exam], now)[0]
