"""The student's My Tests list and the instructions page (Section 6.2)."""

from collections import defaultdict
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.exams.attempts import (
    best_by_student,
    close_if_expired,
    percentage,
    result_visible,
    start_check,
    student_attempts,
    student_exam,
    sync_exam,
)
from app.modules.exams.models import AttemptStatus, Exam, ExamAssignment, ExamAttempt, ExamStatus
from app.modules.exams.schemas import ExamOverview, StudentExamCard
from app.modules.exams.service import effective_status, exam_counts
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User

Tab = Literal["upcoming", "available", "completed"]


def _card(
    exam: Exam,
    attempts: list[ExamAttempt],
    student_id: int,
    now: datetime,
    teacher_name: str,
    question_count: int,
) -> StudentExamCard:
    in_progress = next((a for a in attempts if a.status == AttemptStatus.IN_PROGRESS), None)
    best = best_by_student(a for a in attempts if result_visible(exam, a)).get(student_id)
    latest = attempts[-1] if attempts else None
    return StudentExamCard(
        id=exam.id,
        title=exam.title,
        subject=exam.subject,
        chapter=exam.chapter,
        teacher_name=teacher_name,
        status=effective_status(exam, now),
        starts_at=exam.starts_at,
        ends_at=exam.ends_at,
        duration_minutes=exam.duration_minutes,
        total_marks=exam.total_marks,
        pass_marks=exam.pass_marks,
        question_count=question_count,
        attempts_used=len(attempts),
        max_attempts=exam.max_attempts,
        in_progress_attempt_id=in_progress.id if in_progress else None,
        latest_attempt_id=latest.id if latest else None,
        result_visible=best is not None,
        best_score=best.score if best else None,
        best_percentage=percentage(best.score, exam.total_marks) if best else None,
        passed=best.score >= exam.pass_marks if best and best.score is not None else None,
    )


def _tab(exam: Exam, attempts: list[ExamAttempt], now: datetime) -> Tab:
    status = effective_status(exam, now)
    if status == ExamStatus.SCHEDULED:
        return "upcoming"
    can_try = any(a.status == AttemptStatus.IN_PROGRESS for a in attempts) or (
        len(attempts) < exam.max_attempts
    )
    if status == ExamStatus.LIVE and can_try:
        return "available"
    return "completed"


def my_exams(db: Session, student: User, tab: Tab, now: datetime) -> list[StudentExamCard]:
    exams = db.scalars(
        select(Exam)
        .join(ExamAssignment, ExamAssignment.exam_id == Exam.id)
        .where(
            ExamAssignment.student_id == student.id,
            Exam.removed_at.is_(None),
            Exam.status != ExamStatus.DRAFT,
        )
    ).all()
    if not exams:
        return []
    ids = [e.id for e in exams]
    by_exam: dict[int, list[ExamAttempt]] = defaultdict(list)
    for attempt in db.scalars(
        select(ExamAttempt)
        .where(ExamAttempt.exam_id.in_(ids), ExamAttempt.student_id == student.id)
        .order_by(ExamAttempt.attempt_number)
    ):
        by_exam[attempt.exam_id].append(attempt)
    for exam in exams:
        for attempt in by_exam[exam.id]:
            close_if_expired(db, attempt, now)
        sync_exam(db, exam, now)
    db.commit()

    counts = exam_counts(db, ids)
    profiles = db.scalars(
        select(TeacherProfile).where(TeacherProfile.id.in_({e.teacher_profile_id for e in exams}))
    )
    names = {p.id: p.name for p in profiles}
    cards = [
        _card(
            e,
            by_exam[e.id],
            student.id,
            now,
            names.get(e.teacher_profile_id, "—"),
            counts[e.id].questions,
        )
        for e in exams
        if _tab(e, by_exam[e.id], now) == tab
    ]
    if tab == "upcoming":
        cards.sort(key=lambda c: c.starts_at)
    elif tab == "available":
        cards.sort(key=lambda c: c.ends_at)
    else:
        cards.sort(key=lambda c: c.ends_at, reverse=True)
    return cards


def overview(db: Session, student: User, exam_id: int, now: datetime) -> ExamOverview:
    exam = student_exam(db, student, exam_id)
    attempts = student_attempts(db, exam.id, student.id)
    for attempt in attempts:
        close_if_expired(db, attempt, now)
    sync_exam(db, exam, now)
    db.commit()
    can_start, reason, _ = start_check(db, exam, attempts, student.id, now)
    question_count = exam_counts(db, [exam.id])[exam.id].questions
    teacher = db.get(TeacherProfile, exam.teacher_profile_id)
    card = _card(exam, attempts, student.id, now, teacher.name if teacher else "—", question_count)
    return ExamOverview(
        **card.model_dump(),
        instructions=exam.instructions,
        negative_marking=exam.negative_marking,
        negative_marks_per_wrong=exam.negative_marks_per_wrong,
        result_release=exam.result_release,
        show_correct_answers=exam.show_correct_answers,
        max_tab_switches=exam.max_tab_switches,
        has_question_paper=exam.question_paper_path is not None,
        can_start=can_start,
        blocked_reason=reason,
    )
