"""Background jobs for tests: keep them on the clock and send "starting soon" reminders."""

from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.jobs.registry import job
from app.modules.exams.attempts import GRACE, finish_attempt, sync_exam
from app.modules.exams.models import (
    AttemptStatus,
    Exam,
    ExamAttempt,
    ExamStatus,
    ResultRelease,
    SubmitReason,
)
from app.modules.exams.service import assigned_student_ids, local_time_text
from app.modules.notifications.service import notify

REMINDER_BEFORE = timedelta(hours=1)


@job("exam-clock", every_minutes=1)
def advance_exams(db: Session, now: datetime) -> None:
    """Submit attempts whose time is up, move tests Scheduled -> Live -> Closed, and publish
    instant results once every attempt is marked. Safe to repeat."""
    expired = db.scalars(
        select(ExamAttempt)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .where(
            ExamAttempt.status == AttemptStatus.IN_PROGRESS,
            ExamAttempt.deadline_at <= now - GRACE,
            Exam.removed_at.is_(None),
        )
    ).all()
    for attempt in expired:
        finish_attempt(db, attempt, attempt.deadline_at, SubmitReason.TIME_UP)
    db.flush()

    due = db.scalars(
        select(Exam).where(
            Exam.removed_at.is_(None),
            or_(
                and_(Exam.status == ExamStatus.SCHEDULED, Exam.starts_at <= now),
                and_(Exam.status == ExamStatus.LIVE, Exam.ends_at <= now),
                and_(
                    Exam.status == ExamStatus.CLOSED,
                    Exam.result_release == ResultRelease.INSTANT,
                    Exam.results_published_at.is_(None),
                ),
            ),
        )
    ).all()
    for exam in due:
        sync_exam(db, exam, now)


@job("exam-reminders", every_minutes=5)
def remind_upcoming_exams(db: Session, now: datetime) -> None:
    """Send the "test starting in 1 hour" reminder (Section 9), once per test."""
    exams = db.scalars(
        select(Exam).where(
            Exam.status == ExamStatus.SCHEDULED,
            Exam.removed_at.is_(None),
            Exam.reminder_sent_at.is_(None),
            Exam.starts_at > now,
            Exam.starts_at <= now + REMINDER_BEFORE,
        )
    ).all()
    for exam in exams:
        for student_id in assigned_student_ids(db, exam.id):
            notify(
                db,
                student_id,
                "Test starting soon",
                f"{exam.title} ({exam.subject}) starts at {local_time_text(exam.starts_at)}.",
                link=f"/student/tests/{exam.id}",
                sms=True,
            )
        exam.reminder_sent_at = now
