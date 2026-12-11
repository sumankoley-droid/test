"""Taking a test (Section 6.2) and grading it (Section 6.3).

The server keeps time: an attempt's deadline is fixed when it starts (the earlier of start +
duration and the end of the test window), and the browser only displays it. Answers saved
within GRACE after the deadline still count, so a last-second save is not lost in transit.
Correct answers and explanations never leave the server while an attempt is open.
"""

import random
from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, PermissionDenied, RuleViolation
from app.core.storage import resolve_private_file, save_private_file
from app.modules.exams.models import (
    AUTO_GRADED_TYPES,
    MANUAL_GRADED_TYPES,
    OPTION_TYPES,
    AttemptStatus,
    Exam,
    ExamAnswer,
    ExamAssignment,
    ExamAttempt,
    ExamStatus,
    Question,
    QuestionOption,
    QuestionType,
    ResultRelease,
    SubmitReason,
)
from app.modules.exams.schemas import (
    AnswerState,
    AnswerWrite,
    AttemptOption,
    AttemptQuestion,
    AttemptState,
    GradeRequest,
    GradeResult,
    SubmitResult,
    TabSwitchResult,
)
from app.modules.exams.service import (
    AWAITING_GRADING,
    effective_status,
    ensure_not_removed,
    exam_question_ids,
    get_own_exam,
    local_time_text,
    teacher_profile,
)
from app.modules.notifications.service import notify, notify_parent
from app.modules.payments import access as payment_access
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole

GRACE = timedelta(seconds=5)
_random = random.SystemRandom()


# --- Small helpers ---


def fmt_marks(value: Decimal | None) -> str:
    """Decimal("2.00") -> "2", Decimal("1.75") -> "1.75"."""
    if value is None:
        return "—"
    text = f"{value:.2f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def percentage(score: Decimal | None, total: Decimal) -> float | None:
    if score is None or not total:
        return None
    return round(float(score) / float(total) * 100, 1)


def questions_by_id(db: Session, question_ids: Iterable[int]) -> dict[int, Question]:
    ids = list(question_ids)
    if not ids:
        return {}
    return {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(ids)))}


def ordered_options(question: Question, option_ids: list[int] | None) -> list[QuestionOption]:
    """The question's options in this attempt's (possibly shuffled) order."""
    if not option_ids:
        return list(question.options)
    by_id = {o.id: o for o in question.options}
    ordered = [by_id[i] for i in option_ids if i in by_id]
    return ordered + [o for o in question.options if o.id not in set(option_ids)]


def result_visible(exam: Exam, attempt: ExamAttempt) -> bool:
    """Instant results once the attempt is marked; otherwise after the teacher publishes."""
    if attempt.status != AttemptStatus.EVALUATED:
        return False
    return (
        exam.result_release == ResultRelease.INSTANT or exam.status == ExamStatus.RESULTS_PUBLISHED
    )


def _submitted_or_started(attempt: ExamAttempt) -> datetime:
    return attempt.submitted_at or attempt.started_at


def rank_key(attempt: ExamAttempt) -> tuple:
    """Higher score first; on a tie, whoever submitted earlier."""
    return (-(attempt.score or Decimal("0")), _submitted_or_started(attempt), attempt.student_id)


def best_by_student(attempts: Iterable[ExamAttempt]) -> dict[int, ExamAttempt]:
    """Each student's best evaluated attempt (the one that counts for rank and certificates)."""
    best: dict[int, ExamAttempt] = {}
    for attempt in attempts:
        if attempt.status != AttemptStatus.EVALUATED or attempt.score is None:
            continue
        current = best.get(attempt.student_id)
        if current is None or rank_key(attempt) < rank_key(current):
            best[attempt.student_id] = attempt
    return best


# --- Grading ---


def is_answered(question: Question, answer: ExamAnswer | None) -> bool:
    if answer is None:
        return False
    if question.type in OPTION_TYPES:
        return bool(answer.selected_option_ids)
    if question.type == QuestionType.FILE_UPLOAD:
        return bool(answer.file_path)
    return bool(answer.text_answer and answer.text_answer.strip())


def _normalize(text: str) -> str:
    return " ".join(text.split()).casefold()


def is_right(question: Question, answer: ExamAnswer) -> bool:
    if question.type in OPTION_TYPES:
        correct = {o.id for o in question.options if o.is_correct}
        return set(answer.selected_option_ids or []) == correct
    if question.type == QuestionType.FILL_BLANK:
        accepted = {_normalize(a) for a in question.accepted_answers or []}
        return _normalize(answer.text_answer or "") in accepted
    raise ValueError("Only automatically graded types have a fixed right answer")


def grade_automatically(exam: Exam, question: Question, answer: ExamAnswer, at: datetime) -> None:
    """Full marks if right, minus the negative marks if wrong, zero if unanswered (6.3).
    Short, long and file answers wait for the teacher (marks_awarded stays None)."""
    if not is_answered(question, answer):
        answer.is_correct = None
        answer.marks_awarded = Decimal("0")
        answer.graded_at = at
    elif question.type in AUTO_GRADED_TYPES:
        right = is_right(question, answer)
        answer.is_correct = right
        if right:
            answer.marks_awarded = question.marks
        elif exam.negative_marking:
            answer.marks_awarded = -exam.negative_marks_per_wrong
        else:
            answer.marks_awarded = Decimal("0")
        answer.graded_at = at
    elif answer.graded_at is None:
        answer.is_correct = None
        answer.marks_awarded = None


def recompute(attempt: ExamAttempt, questions: dict[int, Question]) -> None:
    """Counts and score from the answers. The attempt becomes EVALUATED, with a score, once
    no answer is waiting for the teacher."""
    order = set(attempt.question_order or [])
    correct = wrong = unanswered = 0
    pending = False
    total = Decimal("0")
    for answer in attempt.answers:
        question = questions.get(answer.question_id)
        if question is None or answer.question_id not in order:
            continue
        if not is_answered(question, answer):
            unanswered += 1
        elif answer.marks_awarded is None:
            pending = True
        else:
            total += answer.marks_awarded
            if answer.is_correct:
                correct += 1
            else:
                wrong += 1
    attempt.correct_count = correct
    attempt.wrong_count = wrong
    attempt.unanswered_count = unanswered
    if pending:
        attempt.score = None
    else:
        attempt.score = total
        attempt.status = AttemptStatus.EVALUATED


def _grade_attempt(db: Session, exam: Exam, attempt: ExamAttempt) -> None:
    order = attempt.question_order or []
    questions = questions_by_id(db, order)
    answers = {a.question_id: a for a in attempt.answers}
    for question_id in order:
        question = questions.get(question_id)
        if question is None:
            continue
        answer = answers.get(question_id)
        if answer is None:
            answer = ExamAnswer(question_id=question_id, marked_for_review=False)
            attempt.answers.append(answer)
        grade_automatically(exam, question, answer, attempt.submitted_at or attempt.started_at)
    recompute(attempt, questions)


def finish_attempt(db: Session, attempt: ExamAttempt, at: datetime, reason: SubmitReason) -> None:
    """Close an open attempt and grade what can be graded automatically. No-op if closed."""
    if attempt.status != AttemptStatus.IN_PROGRESS:
        return
    attempt.submitted_at = at
    attempt.submit_reason = reason
    attempt.status = (
        AttemptStatus.SUBMITTED if reason == SubmitReason.MANUAL else AttemptStatus.AUTO_SUBMITTED
    )
    exam = db.get(Exam, attempt.exam_id)
    _grade_attempt(db, exam, attempt)
    if attempt.status != AttemptStatus.EVALUATED:
        profile = db.get(TeacherProfile, exam.teacher_profile_id)
        student = db.get(User, attempt.student_id)
        if profile is not None and student is not None:
            notify(
                db,
                profile.user_id,
                "Test submitted: needs marking",
                f"{student.name} submitted {exam.title}. Some answers need your marks.",
                link="/teacher/evaluations",
            )


def expired(attempt: ExamAttempt, now: datetime) -> bool:
    return attempt.status == AttemptStatus.IN_PROGRESS and now >= attempt.deadline_at + GRACE


def close_if_expired(db: Session, attempt: ExamAttempt, now: datetime) -> bool:
    if expired(attempt, now):
        finish_attempt(db, attempt, attempt.deadline_at, SubmitReason.TIME_UP)
        return True
    return False


# --- Test lifecycle ---


def has_unfinished_attempts(db: Session, exam_id: int) -> bool:
    db.flush()
    stmt = select(ExamAttempt.id).where(
        ExamAttempt.exam_id == exam_id,
        ExamAttempt.status.in_([AttemptStatus.IN_PROGRESS, *AWAITING_GRADING]),
    )
    return db.scalar(stmt.limit(1)) is not None


def sync_exam(db: Session, exam: Exam, now: datetime) -> None:
    """Apply the clock to a published test: store its status, submit attempts whose time is
    up once it closes, and finalise instant results when everything is graded."""
    if exam.removed_at is not None or exam.status in (
        ExamStatus.DRAFT,
        ExamStatus.RESULTS_PUBLISHED,
    ):
        return
    exam.status = effective_status(exam, now)
    if exam.status == ExamStatus.CLOSED:
        open_attempts = db.scalars(
            select(ExamAttempt).where(
                ExamAttempt.exam_id == exam.id, ExamAttempt.status == AttemptStatus.IN_PROGRESS
            )
        ).all()
        for attempt in open_attempts:
            close_if_expired(db, attempt, now)
        maybe_finalize_instant(db, exam, now)


def maybe_finalize_instant(db: Session, exam: Exam, now: datetime) -> None:
    """Instant-result tests: Closed -> Results Published once every attempt is marked."""
    if (
        exam.result_release != ResultRelease.INSTANT
        or exam.status != ExamStatus.CLOSED
        or exam.results_published_at is not None
        or exam.removed_at is not None
    ):
        return
    if has_unfinished_attempts(db, exam.id):
        return
    finalize_results(db, exam, now, notify_students=False)


def finalize_results(db: Session, exam: Exam, now: datetime, *, notify_students: bool) -> None:
    """Results become final for everyone: notify, tell parents, and let certificates issue.
    Runs once per test (guarded by results_published_at)."""
    if exam.results_published_at is not None:
        return
    exam.status = ExamStatus.RESULTS_PUBLISHED
    exam.results_published_at = now
    db.flush()
    attempts = db.scalars(
        select(ExamAttempt).where(
            ExamAttempt.exam_id == exam.id, ExamAttempt.status == AttemptStatus.EVALUATED
        )
    ).all()
    for student_id, best in best_by_student(attempts).items():
        student = db.get(User, student_id)
        if student is None:
            continue
        if notify_students:
            notify(
                db,
                student_id,
                "Test results published",
                f"Your result for {exam.title} is out.",
                link=f"/student/tests/{exam.id}/result",
            )
        notify_parent(
            db,
            student,
            "Test result",
            f"{exam.title} ({exam.subject}): {fmt_marks(best.score)} out of "
            f"{fmt_marks(exam.total_marks)} ({percentage(best.score, exam.total_marks)}%).",
        )
    # Imported here: the certificates module reads exams, so a top-level import could cycle.
    from app.modules.certificates import hooks as certificate_hooks

    certificate_hooks.on_exam_results_published(db, exam)


def publish_results(db: Session, teacher: User, exam_id: int, now: datetime) -> Exam:
    """For tests set to show results after the teacher publishes them (Closed -> Published)."""
    exam = get_own_exam(db, teacher, exam_id)
    ensure_not_removed(exam)
    sync_exam(db, exam, now)
    if exam.status == ExamStatus.RESULTS_PUBLISHED:
        raise Conflict("Results are already published")
    if exam.result_release == ResultRelease.INSTANT:
        raise RuleViolation(
            "This test shows results instantly; there is nothing to publish", code="instant_results"
        )
    if exam.status != ExamStatus.CLOSED:
        raise RuleViolation("Publish results once the test has closed", code="exam_not_closed")
    if has_unfinished_attempts(db, exam.id):
        raise RuleViolation(
            "Some answers still need marks. Finish marking before publishing.",
            code="grading_pending",
        )
    finalize_results(db, exam, now, notify_students=True)
    db.commit()
    return exam


def grade_answer(
    db: Session, teacher: User, answer_id: int, data: GradeRequest, now: datetime
) -> GradeResult:
    """Marks for a short, long or file answer (Pending Evaluation, Section 6.3)."""
    answer = db.get(ExamAnswer, answer_id)
    attempt = db.get(ExamAttempt, answer.attempt_id) if answer else None
    exam = db.get(Exam, attempt.exam_id) if attempt else None
    if answer is None or attempt is None or exam is None:
        raise NotFound("Answer not found")
    if exam.teacher_profile_id != teacher_profile(db, teacher).id:
        raise NotFound("Answer not found")
    ensure_not_removed(exam)
    question = db.get(Question, answer.question_id)
    if question is None or question.type not in MANUAL_GRADED_TYPES:
        raise RuleViolation("This answer is marked automatically")
    if attempt.status == AttemptStatus.IN_PROGRESS:
        raise RuleViolation("The student has not submitted this test yet")
    if exam.status == ExamStatus.RESULTS_PUBLISHED:
        raise RuleViolation("Results are already published", code="results_published")
    if not is_answered(question, answer):
        raise RuleViolation("An unanswered question scores zero")
    if data.marks > question.marks:
        raise RuleViolation(f"Give at most {fmt_marks(question.marks)} marks")

    was_evaluated = attempt.status == AttemptStatus.EVALUATED
    answer.marks_awarded = data.marks
    answer.is_correct = data.marks == question.marks  # full marks counts as correct
    answer.teacher_comment = (data.comment or "").strip() or None
    answer.graded_at = now
    recompute(attempt, questions_by_id(db, attempt.question_order or []))
    if (
        attempt.status == AttemptStatus.EVALUATED
        and not was_evaluated
        and exam.result_release == ResultRelease.INSTANT
    ):
        notify(
            db,
            attempt.student_id,
            "Test result ready",
            f"Your answers in {exam.title} have been marked.",
            link=f"/student/tests/{exam.id}/result",
        )
    sync_exam(db, exam, now)
    db.commit()
    return GradeResult(
        answer_id=answer.id,
        marks_awarded=answer.marks_awarded,
        attempt_id=attempt.id,
        attempt_status=attempt.status,
        attempt_score=attempt.score,
    )


# --- Student: finding and starting a test ---


def student_exam(db: Session, student: User, exam_id: int) -> Exam:
    """A test given to this student. Drafts, removed tests and other students' tests: 404."""
    exam = db.get(Exam, exam_id)
    assigned = db.scalar(
        select(ExamAssignment.id).where(
            ExamAssignment.exam_id == exam_id, ExamAssignment.student_id == student.id
        )
    )
    if (
        exam is None
        or not assigned
        or exam.removed_at is not None
        or exam.status == ExamStatus.DRAFT
    ):
        raise NotFound("Test not found")
    return exam


def student_attempts(db: Session, exam_id: int, student_id: int) -> list[ExamAttempt]:
    stmt = (
        select(ExamAttempt)
        .where(ExamAttempt.exam_id == exam_id, ExamAttempt.student_id == student_id)
        .order_by(ExamAttempt.attempt_number)
    )
    return list(db.scalars(stmt))


def start_check(
    db: Session, exam: Exam, attempts: list[ExamAttempt], student_id: int, now: datetime
) -> tuple[bool, str | None, str | None]:
    """(can start or resume, reason shown to the student, error code)."""
    if any(a.status == AttemptStatus.IN_PROGRESS for a in attempts):
        return True, None, None
    status = effective_status(exam, now)
    if status == ExamStatus.SCHEDULED:
        return False, f"The test opens at {local_time_text(exam.starts_at)}.", "exam_not_open"
    if status != ExamStatus.LIVE:
        return False, "This test has ended.", "exam_closed"
    if len(attempts) >= exam.max_attempts:
        return False, "You have used all your attempts.", "no_attempts_left"
    if payment_access.is_blocked_for_overdue(db, student_id):
        return False, "Your fees are overdue. Pay them to take tests.", "fees_overdue"
    return True, None, None


def start_attempt(db: Session, student: User, exam_id: int, now: datetime) -> ExamAttempt:
    """Start a new attempt, or return the open one (a page refresh keeps the same timer)."""
    exam = student_exam(db, student, exam_id)
    sync_exam(db, exam, now)
    attempts = student_attempts(db, exam.id, student.id)
    for attempt in attempts:
        close_if_expired(db, attempt, now)
    current = next((a for a in attempts if a.status == AttemptStatus.IN_PROGRESS), None)
    if current is not None:
        db.commit()
        return current

    allowed, reason, code = start_check(db, exam, attempts, student.id, now)
    if not allowed:
        if code == "fees_overdue":
            raise PermissionDenied(reason or "", code=code)
        raise RuleViolation((reason or "").rstrip("."), code=code)

    question_ids = exam_question_ids(db, exam.id)
    if not question_ids:
        raise RuleViolation("This test has no questions", code="no_questions")
    order = list(question_ids)
    if exam.shuffle_questions:
        _random.shuffle(order)
    option_order: dict[str, list[int]] | None = None
    if exam.shuffle_options:
        option_order = {}
        for question in questions_by_id(db, question_ids).values():
            if question.type in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTIPLE):
                ids = [o.id for o in question.options]
                _random.shuffle(ids)
                option_order[str(question.id)] = ids

    attempt = ExamAttempt(
        exam_id=exam.id,
        student_id=student.id,
        attempt_number=len(attempts) + 1,
        started_at=now,
        deadline_at=min(now + timedelta(minutes=exam.duration_minutes), exam.ends_at),
        status=AttemptStatus.IN_PROGRESS,
        question_order=order,
        option_order=option_order,
        tab_switch_count=0,
    )
    attempt.answers = [ExamAnswer(question_id=qid, marked_for_review=False) for qid in order]
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict(
            "This test is already open in another window. Reload the page.",
            code="already_started",
        ) from None
    return attempt


# --- Student: during the test ---


def own_attempt(db: Session, student: User, attempt_id: int) -> tuple[ExamAttempt, Exam]:
    attempt = db.get(ExamAttempt, attempt_id)
    exam = db.get(Exam, attempt.exam_id) if attempt else None
    if attempt is None or exam is None or attempt.student_id != student.id or exam.removed_at:
        raise NotFound("Attempt not found")
    return attempt, exam


def _answer_state(answer: ExamAnswer) -> AnswerState:
    return AnswerState(
        question_id=answer.question_id,
        selected_option_ids=list(answer.selected_option_ids or []),
        text_answer=answer.text_answer,
        file_name=answer.file_name,
        marked_for_review=answer.marked_for_review,
    )


def attempt_state(db: Session, student: User, attempt_id: int, now: datetime) -> AttemptState:
    attempt, exam = own_attempt(db, student, attempt_id)
    if close_if_expired(db, attempt, now):
        db.commit()
    order = attempt.question_order or []
    questions = questions_by_id(db, order)
    option_order = attempt.option_order or {}
    items = []
    for number, question_id in enumerate(order, start=1):
        question = questions.get(question_id)
        if question is None:
            continue
        options = ordered_options(question, option_order.get(str(question_id)))
        items.append(
            AttemptQuestion(
                id=question.id,
                number=number,
                type=question.type,
                text=question.text,
                has_image=question.has_image,
                marks=question.marks,
                options=[AttemptOption(id=o.id, text=o.text) for o in options],
            )
        )
    answers = {a.question_id: a for a in attempt.answers}
    is_open = attempt.status == AttemptStatus.IN_PROGRESS
    return AttemptState(
        attempt_id=attempt.id,
        exam_id=exam.id,
        exam_title=exam.title,
        subject=exam.subject,
        status=attempt.status,
        attempt_number=attempt.attempt_number,
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
        server_now=now,
        remaining_seconds=max(0, int((attempt.deadline_at - now).total_seconds()))
        if is_open
        else 0,
        tab_switch_count=attempt.tab_switch_count,
        max_tab_switches=exam.max_tab_switches,
        questions=items,
        answers=[_answer_state(answers[qid]) for qid in order if qid in answers],
    )


def _ensure_open(db: Session, attempt: ExamAttempt, now: datetime) -> None:
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise RuleViolation("This test has already been submitted", code="attempt_closed")
    if close_if_expired(db, attempt, now):
        db.commit()
        raise RuleViolation("Time is up. Your answers have been submitted.", code="time_up")


def _answer_for(db: Session, attempt: ExamAttempt, question_id: int) -> tuple[ExamAnswer, Question]:
    if question_id not in (attempt.question_order or []):
        raise NotFound("Question not found")
    question = db.get(Question, question_id)
    if question is None:
        raise NotFound("Question not found")
    answer = next((a for a in attempt.answers if a.question_id == question_id), None)
    if answer is None:
        answer = ExamAnswer(question_id=question_id, marked_for_review=False)
        attempt.answers.append(answer)
    return answer, question


def save_answer(
    db: Session, student: User, attempt_id: int, question_id: int, data: AnswerWrite, now: datetime
) -> AnswerState:
    attempt, _ = own_attempt(db, student, attempt_id)
    _ensure_open(db, attempt, now)
    answer, question = _answer_for(db, attempt, question_id)
    if data.selected_option_ids is not None:
        if question.type not in OPTION_TYPES:
            raise RuleViolation("This question is not answered by choosing options")
        chosen = set(data.selected_option_ids)
        if chosen - {o.id for o in question.options}:
            raise RuleViolation("Unknown option")
        if question.type != QuestionType.MCQ_MULTIPLE and len(chosen) > 1:
            raise RuleViolation("Choose one option")
        answer.selected_option_ids = sorted(chosen)
    if data.text_answer is not None:
        if question.type not in (
            QuestionType.FILL_BLANK,
            QuestionType.SHORT_ANSWER,
            QuestionType.LONG_ANSWER,
        ):
            raise RuleViolation("This question is not answered with text")
        answer.text_answer = data.text_answer.strip() or None
    if data.marked_for_review is not None:
        answer.marked_for_review = data.marked_for_review
    db.commit()
    return _answer_state(answer)


def save_file_answer(
    db: Session, student: User, attempt_id: int, question_id: int, upload: UploadFile, now: datetime
) -> AnswerState:
    attempt, _ = own_attempt(db, student, attempt_id)
    _ensure_open(db, attempt, now)
    answer, question = _answer_for(db, attempt, question_id)
    if question.type != QuestionType.FILE_UPLOAD:
        raise RuleViolation("This question does not take a file")
    answer.file_path = save_private_file(upload, f"exam-answers/{attempt.id}")
    answer.file_name = (upload.filename or "answer")[:255]
    db.commit()
    return _answer_state(answer)


def record_tab_switch(
    db: Session, student: User, attempt_id: int, now: datetime
) -> TabSwitchResult:
    """Counted on the server. Past the test's limit, the attempt is submitted (Section 6.2)."""
    attempt, exam = own_attempt(db, student, attempt_id)
    if attempt.status == AttemptStatus.IN_PROGRESS:
        if not close_if_expired(db, attempt, now):
            attempt.tab_switch_count += 1
            limit = exam.max_tab_switches
            if limit is not None and attempt.tab_switch_count > limit:
                finish_attempt(db, attempt, now, SubmitReason.TAB_SWITCHES)
        db.commit()
    return TabSwitchResult(
        tab_switch_count=attempt.tab_switch_count,
        max_tab_switches=exam.max_tab_switches,
        submitted=attempt.status != AttemptStatus.IN_PROGRESS,
    )


def submit_attempt(db: Session, student: User, attempt_id: int, now: datetime) -> SubmitResult:
    """Submit (with the student's confirmation in the browser). No re-entry afterwards."""
    attempt, exam = own_attempt(db, student, attempt_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise RuleViolation("This test has already been submitted", code="attempt_closed")
    late = now >= attempt.deadline_at
    finish_attempt(
        db,
        attempt,
        attempt.deadline_at if late else now,
        SubmitReason.TIME_UP if late else SubmitReason.MANUAL,
    )
    sync_exam(db, exam, now)
    db.commit()
    return SubmitResult(
        attempt_id=attempt.id, status=attempt.status, result_visible=result_visible(exam, attempt)
    )


def answer_file(db: Session, user: User, answer_id: int) -> tuple[Path, str]:
    """A file answer: the student who sent it, the test's teacher, or an admin."""
    answer = db.get(ExamAnswer, answer_id)
    attempt = db.get(ExamAttempt, answer.attempt_id) if answer else None
    exam = db.get(Exam, attempt.exam_id) if attempt else None
    if answer is None or attempt is None or exam is None or not answer.file_path:
        raise NotFound("File not found")
    allowed = user.role == UserRole.ADMIN or (
        user.role == UserRole.STUDENT and attempt.student_id == user.id
    )
    if user.role == UserRole.TEACHER:
        profile = db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        allowed = profile is not None and profile.id == exam.teacher_profile_id
    if not allowed:
        raise NotFound("File not found")
    return resolve_private_file(answer.file_path), answer.file_name or "answer"
