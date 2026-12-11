"""Online exams (Section 6). Three routers:

- /questions      the teacher's question bank, single and bulk entry
- /exams          tests: teacher management, student attempts, results, files
- /admin/exams    all tests and results; remove an inappropriate test

Fixed paths are declared before /{id} paths so "mine" or "progress" never parse as an id.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile, status
from fastapi.responses import FileResponse, Response

from app.api.deps import AdminUser, CurrentUser, DbSession, StudentUser, TeacherUser
from app.core.clock import utcnow
from app.core.pagination import Page, Pagination
from app.core.pdf import pdf_response
from app.modules.exams import attempts, bulk, results, service, student_views
from app.modules.exams.models import ExamStatus, QuestionType
from app.modules.exams.schemas import (
    AdminExamRow,
    AnswerState,
    AnswerWrite,
    AssignedStudent,
    AssignRequest,
    AssignResult,
    AttemptResult,
    AttemptState,
    BulkCreate,
    BulkCreated,
    BulkPreview,
    EvaluationItem,
    ExamAnalysis,
    ExamDetail,
    ExamOverview,
    ExamSummary,
    ExamWrite,
    GradeRequest,
    GradeResult,
    Progress,
    QuestionFacets,
    QuestionIds,
    QuestionRead,
    QuestionWrite,
    RemoveRequest,
    StudentExamCard,
    SubmitResult,
    TabSwitchResult,
)

questions_router = APIRouter(prefix="/questions", tags=["question bank"])
router = APIRouter(prefix="/exams", tags=["exams"])
admin_router = APIRouter(prefix="/admin/exams", tags=["admin"])


# =========================== Question bank (teacher) ===========================


@questions_router.get("", response_model=Page[QuestionRead])
def list_questions(
    teacher: TeacherUser,
    db: DbSession,
    page: Pagination,
    subject: str | None = None,
    chapter: str | None = None,
    type: QuestionType | None = None,  # noqa: A002 (query parameter name)
    q: str | None = None,
) -> Page[QuestionRead]:
    items, total = service.list_questions(
        db, teacher, page, subject=subject, chapter=chapter, question_type=type, q=q
    )
    return Page(
        items=service.question_reads(db, items, utcnow()),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@questions_router.get("/facets", response_model=QuestionFacets)
def question_facets(
    teacher: TeacherUser, db: DbSession, subject: str | None = None
) -> QuestionFacets:
    return service.question_facets(db, teacher, subject)


@questions_router.get("/bulk/template")
def bulk_template(_: TeacherUser, format: Literal["xlsx", "csv"] = "xlsx") -> Response:  # noqa: A002
    return bulk.template(format)


@questions_router.post("/bulk/preview", response_model=BulkPreview)
def bulk_preview(
    _: TeacherUser,
    file: Annotated[UploadFile, File(description=".xlsx or .csv, laid out like the template")],
    default_subject: Annotated[str | None, Form(max_length=100)] = None,
) -> BulkPreview:
    """Check every row without saving anything."""
    return bulk.preview(file, (default_subject or "").strip() or None)


@questions_router.post("/bulk", response_model=BulkCreated, status_code=status.HTTP_201_CREATED)
def bulk_create(body: BulkCreate, teacher: TeacherUser, db: DbSession) -> BulkCreated:
    return BulkCreated(created=service.create_questions(db, teacher, body.questions))


@questions_router.post("", response_model=QuestionRead, status_code=status.HTTP_201_CREATED)
def create_question(body: QuestionWrite, teacher: TeacherUser, db: DbSession) -> QuestionRead:
    question = service.create_question(db, teacher, body)
    return service.question_reads(db, [question], utcnow())[0]


@questions_router.get("/{question_id}", response_model=QuestionRead)
def get_question(question_id: int, teacher: TeacherUser, db: DbSession) -> QuestionRead:
    profile = service.teacher_profile(db, teacher)
    question = service.get_own_question(db, profile.id, question_id)
    return service.question_reads(db, [question], utcnow())[0]


@questions_router.put("/{question_id}", response_model=QuestionRead)
def update_question(
    question_id: int, body: QuestionWrite, teacher: TeacherUser, db: DbSession
) -> QuestionRead:
    now = utcnow()
    question = service.update_question(db, teacher, question_id, body, now)
    return service.question_reads(db, [question], now)[0]


@questions_router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: int, teacher: TeacherUser, db: DbSession) -> None:
    service.delete_question(db, teacher, question_id)


@questions_router.post(
    "/{question_id}/duplicate", response_model=QuestionRead, status_code=status.HTTP_201_CREATED
)
def duplicate_question(question_id: int, teacher: TeacherUser, db: DbSession) -> QuestionRead:
    question = service.duplicate_question(db, teacher, question_id)
    return service.question_reads(db, [question], utcnow())[0]


@questions_router.post("/{question_id}/image", response_model=QuestionRead)
def upload_question_image(
    question_id: int,
    teacher: TeacherUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PNG or JPEG")],
) -> QuestionRead:
    now = utcnow()
    question = service.set_question_image(db, teacher, question_id, file, now)
    return service.question_reads(db, [question], now)[0]


@questions_router.delete("/{question_id}/image", response_model=QuestionRead)
def remove_question_image(question_id: int, teacher: TeacherUser, db: DbSession) -> QuestionRead:
    now = utcnow()
    question = service.remove_question_image(db, teacher, question_id, now)
    return service.question_reads(db, [question], now)[0]


@questions_router.get("/{question_id}/image", response_class=FileResponse)
def question_image(question_id: int, user: CurrentUser, db: DbSession) -> FileResponse:
    """The teacher, an admin, or a student whose test with this question has opened."""
    path = service.question_image_file(db, user, question_id, utcnow())
    return FileResponse(path, content_disposition_type="inline")


# =========================== Tests: fixed paths ===========================


@router.get("/mine", response_model=list[StudentExamCard])
def my_tests(
    student: StudentUser,
    db: DbSession,
    tab: Literal["upcoming", "available", "completed"] = "available",
) -> list[StudentExamCard]:
    """My Tests (6.2): Upcoming, Available now, or Completed."""
    return student_views.my_exams(db, student, tab, utcnow())


@router.get("/progress", response_model=Progress)
def my_progress(student: StudentUser, db: DbSession) -> Progress:
    return results.progress(db, student)


@router.get("/evaluations", response_model=list[EvaluationItem])
def pending_evaluations(
    teacher: TeacherUser, db: DbSession, exam_id: int | None = None
) -> list[EvaluationItem]:
    return results.pending_evaluations(db, teacher, exam_id)


@router.put("/answers/{answer_id}/grade", response_model=GradeResult)
def grade_answer(
    answer_id: int, body: GradeRequest, teacher: TeacherUser, db: DbSession
) -> GradeResult:
    return attempts.grade_answer(db, teacher, answer_id, body, utcnow())


@router.get("/answers/{answer_id}/file", response_class=FileResponse)
def answer_file(answer_id: int, user: CurrentUser, db: DbSession) -> FileResponse:
    path, filename = attempts.answer_file(db, user, answer_id)
    return FileResponse(path, filename=filename, content_disposition_type="inline")


@router.get("/attempts/{attempt_id}", response_model=AttemptState)
def get_attempt(attempt_id: int, student: StudentUser, db: DbSession) -> AttemptState:
    """The exam screen's state. Never contains correct answers or explanations."""
    return attempts.attempt_state(db, student, attempt_id, utcnow())


@router.put("/attempts/{attempt_id}/answers/{question_id}", response_model=AnswerState)
def save_answer(
    attempt_id: int, question_id: int, body: AnswerWrite, student: StudentUser, db: DbSession
) -> AnswerState:
    return attempts.save_answer(db, student, attempt_id, question_id, body, utcnow())


@router.post("/attempts/{attempt_id}/answers/{question_id}/file", response_model=AnswerState)
def save_file_answer(
    attempt_id: int,
    question_id: int,
    student: StudentUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="Photo or PDF of written work")],
) -> AnswerState:
    return attempts.save_file_answer(db, student, attempt_id, question_id, file, utcnow())


@router.post("/attempts/{attempt_id}/tab-switch", response_model=TabSwitchResult)
def tab_switch(attempt_id: int, student: StudentUser, db: DbSession) -> TabSwitchResult:
    return attempts.record_tab_switch(db, student, attempt_id, utcnow())


@router.post("/attempts/{attempt_id}/submit", response_model=SubmitResult)
def submit(attempt_id: int, student: StudentUser, db: DbSession) -> SubmitResult:
    return attempts.submit_attempt(db, student, attempt_id, utcnow())


@router.get("/attempts/{attempt_id}/result", response_model=AttemptResult)
def attempt_result(attempt_id: int, student: StudentUser, db: DbSession) -> AttemptResult:
    return results.student_result(db, student, attempt_id, utcnow())


@router.get("/attempts/{attempt_id}/review", response_model=AttemptResult)
def attempt_review(attempt_id: int, teacher: TeacherUser, db: DbSession) -> AttemptResult:
    """The teacher's view of one student's attempt, with correct answers."""
    return results.teacher_review(db, teacher, attempt_id)


@router.get("/attempts/{attempt_id}/result-card.pdf")
def result_card(attempt_id: int, user: CurrentUser, db: DbSession) -> Response:
    data, filename = results.result_card_pdf(db, user, attempt_id)
    return pdf_response(data, filename, inline=False)


# =========================== Tests: teacher ===========================


@router.get("", response_model=Page[ExamSummary])
def list_tests(
    teacher: TeacherUser, db: DbSession, page: Pagination, status: ExamStatus | None = None
) -> Page[ExamSummary]:
    items, total = service.list_exams(db, teacher, page, status, utcnow())
    return Page(items=items, total=total, page=page.page, page_size=page.page_size)


@router.post("", response_model=ExamDetail, status_code=status.HTTP_201_CREATED)
def create_test(body: ExamWrite, teacher: TeacherUser, db: DbSession) -> ExamDetail:
    exam = service.create_exam(db, teacher, body)
    return service.exam_detail(db, exam, utcnow())


@router.get("/{exam_id}", response_model=ExamDetail)
def get_test(exam_id: int, teacher: TeacherUser, db: DbSession) -> ExamDetail:
    now = utcnow()
    exam = service.get_own_exam(db, teacher, exam_id)
    attempts.sync_exam(db, exam, now)
    db.commit()
    return service.exam_detail(db, exam, now)


@router.put("/{exam_id}", response_model=ExamDetail)
def update_test(exam_id: int, body: ExamWrite, teacher: TeacherUser, db: DbSession) -> ExamDetail:
    now = utcnow()
    return service.exam_detail(db, service.update_exam(db, teacher, exam_id, body, now), now)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test(exam_id: int, teacher: TeacherUser, db: DbSession) -> None:
    service.delete_exam(db, teacher, exam_id, utcnow())


@router.put("/{exam_id}/questions", response_model=ExamDetail)
def set_test_questions(
    exam_id: int, body: QuestionIds, teacher: TeacherUser, db: DbSession
) -> ExamDetail:
    now = utcnow()
    exam = service.set_exam_questions(db, teacher, exam_id, body.question_ids, now)
    return service.exam_detail(db, exam, now)


@router.post("/{exam_id}/assign", response_model=AssignResult)
def assign_test(
    exam_id: int, body: AssignRequest, teacher: TeacherUser, db: DbSession
) -> AssignResult:
    """Assign to all students, chosen students, or batches. The first call publishes the test."""
    now = utcnow()
    added = service.assign_exam(db, teacher, exam_id, body.audience, now)
    exam = service.get_own_exam(db, teacher, exam_id)
    return AssignResult(exam=service.exam_detail(db, exam, now), newly_assigned=added)


@router.get("/{exam_id}/students", response_model=list[AssignedStudent])
def assigned_students(exam_id: int, teacher: TeacherUser, db: DbSession) -> list[AssignedStudent]:
    return service.assigned_students(db, teacher, exam_id)


@router.post("/{exam_id}/publish-results", response_model=ExamDetail)
def publish_results(exam_id: int, teacher: TeacherUser, db: DbSession) -> ExamDetail:
    now = utcnow()
    exam = attempts.publish_results(db, teacher, exam_id, now)
    return service.exam_detail(db, exam, now)


@router.get("/{exam_id}/analysis", response_model=ExamAnalysis)
def test_analysis(exam_id: int, teacher: TeacherUser, db: DbSession) -> ExamAnalysis:
    return results.teacher_analysis(db, teacher, exam_id, utcnow())


@router.get("/{exam_id}/analysis.xlsx")
def test_analysis_excel(exam_id: int, teacher: TeacherUser, db: DbSession) -> Response:
    return results.analysis_xlsx(results.teacher_analysis(db, teacher, exam_id, utcnow()))


@router.post("/{exam_id}/question-paper", response_model=ExamDetail)
def upload_question_paper(
    exam_id: int,
    teacher: TeacherUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PDF")],
) -> ExamDetail:
    now = utcnow()
    exam = service.set_question_paper(db, teacher, exam_id, file, now)
    return service.exam_detail(db, exam, now)


@router.delete("/{exam_id}/question-paper", response_model=ExamDetail)
def remove_question_paper(exam_id: int, teacher: TeacherUser, db: DbSession) -> ExamDetail:
    now = utcnow()
    exam = service.remove_question_paper(db, teacher, exam_id, now)
    return service.exam_detail(db, exam, now)


@router.get("/{exam_id}/question-paper", response_class=FileResponse)
def question_paper(exam_id: int, user: CurrentUser, db: DbSession) -> FileResponse:
    path, filename = service.question_paper_file(db, user, exam_id, utcnow())
    return FileResponse(path, filename=filename, content_disposition_type="inline")


# =========================== Tests: student ===========================


@router.get("/{exam_id}/overview", response_model=ExamOverview)
def test_overview(exam_id: int, student: StudentUser, db: DbSession) -> ExamOverview:
    """The instructions page (6.2): settings, attempts left, and whether the test can start."""
    return student_views.overview(db, student, exam_id, utcnow())


@router.post(
    "/{exam_id}/attempts", response_model=AttemptState, status_code=status.HTTP_201_CREATED
)
def start_test(exam_id: int, student: StudentUser, db: DbSession) -> AttemptState:
    """Start the test, or resume the open attempt (the timer keeps running on the server)."""
    now = utcnow()
    attempt = attempts.start_attempt(db, student, exam_id, now)
    return attempts.attempt_state(db, student, attempt.id, now)


# =========================== Admin ===========================


@admin_router.get("", response_model=Page[AdminExamRow])
def admin_list_tests(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: ExamStatus | None = None,
    q: str | None = None,
    removed: bool | None = None,
) -> Page[AdminExamRow]:
    items, total = service.admin_list(db, page, utcnow(), status=status, q=q, removed=removed)
    return Page(items=items, total=total, page=page.page, page_size=page.page_size)


@admin_router.get("/{exam_id}/analysis", response_model=ExamAnalysis)
def admin_test_analysis(exam_id: int, _: AdminUser, db: DbSession) -> ExamAnalysis:
    return results.admin_analysis(db, exam_id, utcnow())


@admin_router.get("/{exam_id}/analysis.xlsx")
def admin_test_analysis_excel(exam_id: int, _: AdminUser, db: DbSession) -> Response:
    return results.analysis_xlsx(results.admin_analysis(db, exam_id, utcnow()))


@admin_router.post("/{exam_id}/remove", response_model=AdminExamRow)
def admin_remove_test(
    exam_id: int, body: RemoveRequest, admin: AdminUser, db: DbSession
) -> AdminExamRow:
    """Remove an inappropriate test: hidden from students; the teacher is told why."""
    return service.remove_exam(db, admin, exam_id, body.reason, utcnow())


# Every router of this module; app/api/router.py mounts them all.
routers = [questions_router, router, admin_router]
