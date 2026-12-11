"""Results and review, teacher analysis with Excel export, PDF result cards, the student's
progress page and the Pending Evaluation list (Section 6.3)."""

import io
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from xml.sax.saxutils import escape

from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.excel import XLSX_MEDIA_TYPE
from app.core.exceptions import NotFound, RuleViolation
from app.core.pdf import simple_document
from app.modules.exams.attempts import (
    best_by_student,
    close_if_expired,
    fmt_marks,
    is_answered,
    ordered_options,
    own_attempt,
    percentage,
    questions_by_id,
    rank_key,
    result_visible,
    sync_exam,
)
from app.modules.exams.models import (
    MANUAL_GRADED_TYPES,
    AttemptStatus,
    Exam,
    ExamAnswer,
    ExamAssignment,
    ExamAttempt,
    ExamStatus,
    Question,
    QuestionType,
    ResultRelease,
)
from app.modules.exams.schemas import (
    AnalysisSummary,
    AttemptBrief,
    AttemptResult,
    EvaluationItem,
    ExamAnalysis,
    Progress,
    ProgressPoint,
    QuestionStat,
    ReviewItem,
    ReviewOption,
    StudentResultRow,
    SubjectPerformance,
)
from app.modules.exams.service import (
    AWAITING_GRADING,
    exam_counts,
    exam_questions,
    get_own_exam,
    local_time_text,
    summarize,
    teacher_profile,
)
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole


def _time_taken(attempt: ExamAttempt) -> int | None:
    if attempt.submitted_at is None:
        return None
    return int((attempt.submitted_at - attempt.started_at).total_seconds())


def _review(
    exam: Exam, attempt: ExamAttempt, questions: dict[int, Question], show_answers: bool
) -> list[ReviewItem]:
    answers = {a.question_id: a for a in attempt.answers}
    option_order = attempt.option_order or {}
    items = []
    for number, question_id in enumerate(attempt.question_order or [], start=1):
        question = questions.get(question_id)
        if question is None:
            continue
        answer = answers.get(question_id)
        selected = set(answer.selected_option_ids or []) if answer else set()
        if not is_answered(question, answer):
            outcome = "unanswered"
        elif answer is None or answer.marks_awarded is None:
            outcome = "pending"
        else:
            outcome = "correct" if answer.is_correct else "wrong"
        items.append(
            ReviewItem(
                number=number,
                question_id=question.id,
                answer_id=answer.id if answer else None,
                type=question.type,
                text=question.text,
                has_image=question.has_image,
                marks=question.marks,
                options=[
                    ReviewOption(
                        id=o.id,
                        text=o.text,
                        selected=o.id in selected,
                        is_correct=o.is_correct if show_answers else None,
                    )
                    for o in ordered_options(question, option_order.get(str(question.id)))
                ],
                text_answer=answer.text_answer if answer else None,
                file_name=answer.file_name if answer else None,
                outcome=outcome,
                marks_awarded=answer.marks_awarded if answer else None,
                accepted_answers=list(question.accepted_answers or [])
                if show_answers and question.type == QuestionType.FILL_BLANK
                else None,
                explanation=question.explanation,
                teacher_comment=answer.teacher_comment if answer else None,
            )
        )
    return items


def attempt_result(
    db: Session, attempt: ExamAttempt, exam: Exam, *, teacher_view: bool
) -> AttemptResult:
    """The result page (6.3). Students see it once released; teachers and admins always, with
    the correct answers. Scores stay hidden until every answer is marked."""
    visible = teacher_view or result_visible(exam, attempt)
    show_answers = teacher_view or (visible and exam.show_correct_answers)
    student = db.get(User, attempt.student_id)
    teacher = db.get(TeacherProfile, exam.teacher_profile_id)
    mine = db.scalars(
        select(ExamAttempt)
        .where(ExamAttempt.exam_id == exam.id, ExamAttempt.student_id == attempt.student_id)
        .order_by(ExamAttempt.attempt_number)
    ).all()

    message = None
    if not visible:
        if attempt.status == AttemptStatus.IN_PROGRESS:
            message = "This attempt is still in progress."
        elif attempt.status in AWAITING_GRADING:
            message = "Your answers are being marked by your teacher."
        else:
            message = "Your teacher will publish the results after the test closes."

    rank = ranked = None
    evaluated = attempt.status == AttemptStatus.EVALUATED
    if visible and evaluated:
        all_evaluated = db.scalars(
            select(ExamAttempt).where(
                ExamAttempt.exam_id == exam.id, ExamAttempt.status == AttemptStatus.EVALUATED
            )
        ).all()
        ordered = sorted(best_by_student(all_evaluated).values(), key=rank_key)
        ranked = len(ordered)
        rank = next(
            (i for i, a in enumerate(ordered, start=1) if a.student_id == attempt.student_id), None
        )

    score = attempt.score if visible else None
    review = (
        _review(exam, attempt, questions_by_id(db, attempt.question_order or []), show_answers)
        if visible
        else []
    )
    return AttemptResult(
        attempt_id=attempt.id,
        exam_id=exam.id,
        exam_title=exam.title,
        subject=exam.subject,
        teacher_name=teacher.name if teacher else "—",
        student_id=attempt.student_id,
        student_name=student.name if student else "—",
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        submit_reason=attempt.submit_reason,
        result_visible=visible and evaluated,
        message=message,
        score=score,
        total_marks=exam.total_marks,
        pass_marks=exam.pass_marks,
        percentage=percentage(score, exam.total_marks),
        passed=score >= exam.pass_marks if score is not None else None,
        correct_count=attempt.correct_count if visible else None,
        wrong_count=attempt.wrong_count if visible else None,
        unanswered_count=attempt.unanswered_count if visible else None,
        time_taken_seconds=_time_taken(attempt),
        rank=rank,
        ranked_students=ranked,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        tab_switch_count=attempt.tab_switch_count,
        show_correct_answers=show_answers,
        review=review,
        attempts=[
            AttemptBrief(
                attempt_id=a.id,
                attempt_number=a.attempt_number,
                status=a.status,
                submitted_at=a.submitted_at,
                score=a.score if teacher_view or result_visible(exam, a) else None,
                result_visible=teacher_view or result_visible(exam, a),
            )
            for a in mine
        ],
    )


def student_result(db: Session, student: User, attempt_id: int, now: datetime) -> AttemptResult:
    attempt, exam = own_attempt(db, student, attempt_id)
    changed = close_if_expired(db, attempt, now)
    sync_exam(db, exam, now)
    if changed or db.dirty:
        db.commit()
    return attempt_result(db, attempt, exam, teacher_view=False)


def teacher_review(db: Session, teacher: User, attempt_id: int) -> AttemptResult:
    attempt = db.get(ExamAttempt, attempt_id)
    if attempt is None:
        raise NotFound("Attempt not found")
    exam = get_own_exam(db, teacher, attempt.exam_id)
    return attempt_result(db, attempt, exam, teacher_view=True)


def result_card_pdf(db: Session, user: User, attempt_id: int) -> tuple[bytes, str]:
    """Downloadable PDF result card (6.3), once the result is released."""
    attempt = db.get(ExamAttempt, attempt_id)
    exam = db.get(Exam, attempt.exam_id) if attempt else None
    if attempt is None or exam is None:
        raise NotFound("Attempt not found")
    if user.role == UserRole.STUDENT:
        if attempt.student_id != user.id or exam.removed_at is not None:
            raise NotFound("Attempt not found")
        teacher_view = False
    elif user.role == UserRole.TEACHER:
        get_own_exam(db, user, exam.id)
        teacher_view = True
    else:
        teacher_view = True
    result = attempt_result(db, attempt, exam, teacher_view=teacher_view)
    if not result.result_visible or result.score is None:
        raise RuleViolation("The result is not available yet", code="result_not_ready")

    minutes, seconds = divmod(result.time_taken_seconds or 0, 60)
    rank_text = f"{result.rank} of {result.ranked_students}" if result.rank else "—"
    subject = exam.subject + (f", {exam.chapter}" if exam.chapter else "")
    details = [
        ("Student", result.student_name),
        ("Test", exam.title),
        ("Subject", subject),
        ("Teacher", result.teacher_name),
        ("Score", f"{fmt_marks(result.score)} out of {fmt_marks(result.total_marks)}"),
        ("Percentage", f"{result.percentage}%"),
        ("Result", "Pass" if result.passed else "Fail"),
        (
            "Correct / wrong / unanswered",
            f"{result.correct_count} / {result.wrong_count} / {result.unanswered_count}",
        ),
        ("Time taken", f"{minutes} min {seconds} s"),
        ("Rank", rank_text),
        ("Attempt", str(result.attempt_number)),
        ("Submitted", local_time_text(result.submitted_at) if result.submitted_at else "—"),
    ]
    rows = []
    for item in result.review:
        text = " ".join(item.text.split())
        rows.append(
            [
                str(item.number),
                text if len(text) <= 70 else text[:67] + "...",
                item.outcome.capitalize(),
                f"{fmt_marks(item.marks_awarded)} / {fmt_marks(item.marks)}",
            ]
        )
    pdf = simple_document(
        escape(f"Result card: {exam.title}"),
        subtitle=escape(f"{subject} · {result.teacher_name}"),
        details=details,
        table=(["#", "Question", "Outcome", "Marks"], rows),
    )
    return pdf, f"result-card-{exam.id}-{attempt.id}"


# --- Teacher and admin analysis ---


def analysis(db: Session, exam: Exam, now: datetime) -> ExamAnalysis:
    counts = exam_counts(db, [exam.id])[exam.id]
    students = db.scalars(
        select(User)
        .join(ExamAssignment, ExamAssignment.student_id == User.id)
        .where(ExamAssignment.exam_id == exam.id)
        .order_by(User.name)
    ).all()
    attempts = db.scalars(
        select(ExamAttempt)
        .where(ExamAttempt.exam_id == exam.id)
        .order_by(ExamAttempt.attempt_number)
    ).all()
    by_student: dict[int, list[ExamAttempt]] = defaultdict(list)
    for attempt in attempts:
        by_student[attempt.student_id].append(attempt)
    best = best_by_student(attempts)
    ranks = {a.student_id: i for i, a in enumerate(sorted(best.values(), key=rank_key), start=1)}

    rows = []
    for student in students:
        mine = by_student.get(student.id, [])
        top = best.get(student.id)
        if top is not None:
            status, chosen = "evaluated", top
        elif any(a.status == AttemptStatus.IN_PROGRESS for a in mine):
            status, chosen = "in_progress", mine[-1]
        elif any(a.status in AWAITING_GRADING for a in mine):
            status, chosen = "awaiting_evaluation", mine[-1]
        else:
            status, chosen = "not_attempted", None
        rows.append(
            StudentResultRow(
                student_id=student.id,
                name=student.name,
                email=student.email,
                attempts_used=len(mine),
                status=status,
                attempt_id=chosen.id if chosen else None,
                score=top.score if top else None,
                percentage=percentage(top.score, exam.total_marks) if top else None,
                passed=top.score >= exam.pass_marks if top else None,
                rank=ranks.get(student.id),
                time_taken_seconds=_time_taken(chosen) if chosen else None,
                submitted_at=chosen.submitted_at if chosen else None,
                tab_switch_count=chosen.tab_switch_count if chosen else None,
            )
        )

    scores = [a.score for a in best.values() if a.score is not None]
    average = (
        (sum(scores, Decimal("0")) / len(scores)).quantize(Decimal("0.01")) if scores else None
    )
    passed = sum(1 for s in scores if s >= exam.pass_marks)
    summary = AnalysisSummary(
        assigned=len(students),
        attempted=sum(1 for r in rows if r.status != "not_attempted"),
        evaluated=len(scores),
        awaiting_evaluation=sum(1 for r in rows if r.status == "awaiting_evaluation"),
        average_score=average,
        highest_score=max(scores) if scores else None,
        lowest_score=min(scores) if scores else None,
        average_percentage=percentage(average, exam.total_marks),
        pass_percentage=round(passed / len(scores) * 100, 1) if scores else None,
    )

    stats = []
    best_answers = {a.student_id: {x.question_id: x for x in a.answers} for a in best.values()}
    for number, question in enumerate(exam_questions(db, exam.id), start=1):
        correct = wrong = unanswered = pending = 0
        for answers in best_answers.values():
            answer = answers.get(question.id)
            if not is_answered(question, answer):
                unanswered += 1
            elif answer is None or answer.marks_awarded is None:
                pending += 1
            elif answer.is_correct:
                correct += 1
            else:
                wrong += 1
        stats.append(
            QuestionStat(
                question_id=question.id,
                number=number,
                text=question.text,
                type=question.type,
                marks=question.marks,
                correct=correct,
                wrong=wrong,
                unanswered=unanswered,
                pending=pending,
                percent_wrong=round(wrong / len(best_answers) * 100, 1) if best_answers else None,
            )
        )
    return ExamAnalysis(
        exam=summarize(exam, counts, now), summary=summary, students=rows, questions=stats
    )


def teacher_analysis(db: Session, teacher: User, exam_id: int, now: datetime) -> ExamAnalysis:
    exam = get_own_exam(db, teacher, exam_id)
    sync_exam(db, exam, now)
    db.commit()
    return analysis(db, exam, now)


def admin_analysis(db: Session, exam_id: int, now: datetime) -> ExamAnalysis:
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise NotFound("Test not found")
    sync_exam(db, exam, now)
    db.commit()
    return analysis(db, exam, now)


_STATUS_TEXT = {
    "evaluated": "Evaluated",
    "awaiting_evaluation": "Awaiting marks",
    "in_progress": "In progress",
    "not_attempted": "Not attempted",
}


def analysis_xlsx(result: ExamAnalysis) -> Response:
    """Excel export (6.3): students, question difficulty and a summary, one sheet each."""
    exam = result.exam
    workbook = Workbook()
    students = workbook.active
    students.title = "Students"
    students.append(
        [
            "Rank",
            "Student",
            "Email",
            "Status",
            "Attempts",
            "Score",
            "Total marks",
            "Percentage",
            "Result",
            "Time taken (min)",
            "Submitted",
            "Tab switches",
        ]
    )
    for row in sorted(result.students, key=lambda r: (r.rank is None, r.rank or 0, r.name)):
        students.append(
            [
                row.rank,
                row.name,
                row.email,
                _STATUS_TEXT[row.status],
                row.attempts_used,
                float(row.score) if row.score is not None else None,
                float(exam.total_marks),
                row.percentage,
                ("Pass" if row.passed else "Fail") if row.passed is not None else None,
                round(row.time_taken_seconds / 60, 1) if row.time_taken_seconds else None,
                local_time_text(row.submitted_at) if row.submitted_at else None,
                row.tab_switch_count,
            ]
        )
    questions = workbook.create_sheet("Questions")
    questions.append(
        [
            "#",
            "Question",
            "Type",
            "Marks",
            "Correct",
            "Wrong",
            "Unanswered",
            "Awaiting marks",
            "% wrong",
        ]
    )
    for stat in result.questions:
        questions.append(
            [
                stat.number,
                stat.text,
                stat.type.value.replace("_", " "),
                float(stat.marks),
                stat.correct,
                stat.wrong,
                stat.unanswered,
                stat.pending,
                stat.percent_wrong,
            ]
        )
    summary = workbook.create_sheet("Summary")
    s = result.summary
    for label, value in [
        ("Test", exam.title),
        ("Subject", exam.subject),
        ("Total marks", float(exam.total_marks)),
        ("Pass marks", float(exam.pass_marks)),
        ("Assigned", s.assigned),
        ("Attempted", s.attempted),
        ("Evaluated", s.evaluated),
        ("Average score", float(s.average_score) if s.average_score is not None else None),
        ("Highest score", float(s.highest_score) if s.highest_score is not None else None),
        ("Lowest score", float(s.lowest_score) if s.lowest_score is not None else None),
        ("Pass %", s.pass_percentage),
    ]:
        summary.append([label, value])
    for sheet in (students, questions):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
    for sheet in workbook.worksheets:
        for column in sheet.columns:
            width = max((len(str(c.value)) for c in column if c.value is not None), default=8)
            sheet.column_dimensions[column[0].column_letter].width = min(max(width + 2, 10), 60)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return Response(
        content=buffer.getvalue(),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="test-{exam.id}-results.xlsx"'},
    )


# --- Pending Evaluation ---


def pending_evaluations(
    db: Session, teacher: User, exam_id: int | None = None
) -> list[EvaluationItem]:
    """Short, long and file answers waiting for marks, oldest submission first."""
    profile = teacher_profile(db, teacher)
    stmt = (
        select(ExamAnswer, ExamAttempt, Exam, Question, User)
        .join(ExamAttempt, ExamAttempt.id == ExamAnswer.attempt_id)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .join(Question, Question.id == ExamAnswer.question_id)
        .join(User, User.id == ExamAttempt.student_id)
        .where(
            Exam.teacher_profile_id == profile.id,
            Exam.removed_at.is_(None),
            ExamAttempt.status.in_(AWAITING_GRADING),
            ExamAnswer.marks_awarded.is_(None),
            Question.type.in_(list(MANUAL_GRADED_TYPES)),
        )
        .order_by(ExamAttempt.submitted_at, ExamAttempt.id, ExamAnswer.id)
    )
    if exam_id is not None:
        stmt = stmt.where(Exam.id == exam_id)
    return [
        EvaluationItem(
            answer_id=answer.id,
            attempt_id=attempt.id,
            exam_id=exam.id,
            exam_title=exam.title,
            student_id=student.id,
            student_name=student.name,
            question_id=question.id,
            question_text=question.text,
            question_type=question.type,
            max_marks=question.marks,
            text_answer=answer.text_answer,
            file_name=answer.file_name,
            marks_awarded=answer.marks_awarded,
            teacher_comment=answer.teacher_comment,
            submitted_at=attempt.submitted_at,
        )
        for answer, attempt, exam, question, student in db.execute(stmt)
    ]


# --- Student progress ---


def progress(db: Session, student: User) -> Progress:
    """Score over time and subject-wise performance (6.3), from released results only."""
    rows = db.execute(
        select(ExamAttempt, Exam)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .where(
            ExamAttempt.student_id == student.id,
            ExamAttempt.status == AttemptStatus.EVALUATED,
            Exam.removed_at.is_(None),
        )
    ).all()
    best: dict[int, tuple[ExamAttempt, Exam]] = {}
    for attempt, exam in rows:
        released = (
            exam.result_release == ResultRelease.INSTANT
            or exam.status == ExamStatus.RESULTS_PUBLISHED
        )
        if not released or attempt.score is None:
            continue
        current = best.get(exam.id)
        if current is None or rank_key(attempt) < rank_key(current[0]):
            best[exam.id] = (attempt, exam)

    points = []
    for attempt, exam in sorted(
        best.values(), key=lambda pair: pair[0].submitted_at or pair[0].started_at
    ):
        points.append(
            ProgressPoint(
                exam_id=exam.id,
                title=exam.title,
                subject=exam.subject,
                date=attempt.submitted_at or attempt.started_at,
                score=attempt.score,
                total_marks=exam.total_marks,
                percentage=percentage(attempt.score, exam.total_marks) or 0.0,
                passed=attempt.score >= exam.pass_marks,
            )
        )
    groups: dict[str, list[ProgressPoint]] = defaultdict(list)
    names: dict[str, str] = {}
    for point in points:
        key = point.subject.casefold()
        names.setdefault(key, point.subject)
        groups[key].append(point)
    subjects = [
        SubjectPerformance(
            subject=names[key],
            tests=len(items),
            average_percentage=round(sum(p.percentage for p in items) / len(items), 1),
            best_percentage=max(p.percentage for p in items),
        )
        for key, items in sorted(groups.items())
    ]
    return Progress(points=points, subjects=subjects)
