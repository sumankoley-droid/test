from datetime import timedelta
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.fields import ShortText, UTCDateTime, UTCDateTimeIn
from app.modules.batches.schemas import Audience
from app.modules.exams.models import (
    AttemptStatus,
    ExamStatus,
    QuestionType,
    ResultRelease,
    SubmitReason,
)

Marks = Annotated[Decimal, Field(gt=0, le=1000, max_digits=6, decimal_places=2)]
Text1000 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Answer255 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
OptionalChapter = Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None


# --- Question bank ---


class OptionWrite(BaseModel):
    text: Text1000
    is_correct: bool = False


class QuestionWrite(BaseModel):
    """One question for the bank (Section 6.1). The rules depend on the type."""

    subject: ShortText
    chapter: OptionalChapter = None
    type: QuestionType
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]
    marks: Marks
    explanation: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None
    ) = None
    options: list[OptionWrite] = Field(default_factory=list, max_length=10)
    accepted_answers: list[Answer255] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _rules_for_type(self) -> "QuestionWrite":
        correct = sum(o.is_correct for o in self.options)
        if self.type in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTIPLE):
            if len(self.options) < 2:
                raise ValueError("Add at least two options")
            texts = [o.text.casefold() for o in self.options]
            if len(set(texts)) != len(texts):
                raise ValueError("Each option must be different")
            if self.type == QuestionType.MCQ_SINGLE and correct != 1:
                raise ValueError("Mark exactly one option as correct")
            if self.type == QuestionType.MCQ_MULTIPLE and correct < 1:
                raise ValueError("Mark at least one option as correct")
            self.accepted_answers = []
        elif self.type == QuestionType.TRUE_FALSE:
            texts = sorted(o.text.casefold() for o in self.options)
            if texts != ["false", "true"] or correct != 1:
                raise ValueError(
                    "A true/false question needs the options True and False, one correct"
                )
            self.accepted_answers = []
        elif self.type == QuestionType.FILL_BLANK:
            if not self.accepted_answers:
                raise ValueError("Add at least one accepted answer")
            self.options = []
        else:  # short, long and file answers are graded by the teacher
            self.options = []
            self.accepted_answers = []
        self.chapter = self.chapter or None
        self.explanation = self.explanation or None
        return self


class OptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    is_correct: bool
    position: int


class QuestionRead(BaseModel):
    """A bank question as its teacher sees it, correct answers included."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    chapter: str | None
    type: QuestionType
    text: str
    has_image: bool
    marks: Decimal
    explanation: str | None
    options: list[OptionRead]
    accepted_answers: list[str]
    created_at: UTCDateTime
    used_in_tests: int = 0
    locked: bool = False  # in a test that has started: can no longer be changed

    @field_validator("accepted_answers", mode="before")
    @classmethod
    def _none_to_list(cls, value: object) -> object:
        return [] if value is None else value


class QuestionFacets(BaseModel):
    subjects: list[str]
    chapters: list[str]


class BulkRow(BaseModel):
    row: int  # spreadsheet row number (the header is row 1)
    question: QuestionWrite | None
    errors: list[str]
    values: dict[str, str]


class BulkPreview(BaseModel):
    rows: list[BulkRow]
    valid: int
    invalid: int


class BulkCreate(BaseModel):
    questions: list[QuestionWrite] = Field(min_length=1, max_length=500)


class BulkCreated(BaseModel):
    created: int


# --- Tests (teacher) ---


class ExamWrite(BaseModel):
    """Test settings (Section 6.1). Total marks are the sum of the questions' marks."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    subject: ShortText
    chapter: OptionalChapter = None
    instructions: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None
    ) = None
    duration_minutes: int = Field(ge=1, le=600)
    starts_at: UTCDateTimeIn
    ends_at: UTCDateTimeIn
    pass_marks: Decimal = Field(ge=0, le=100000, max_digits=7, decimal_places=2)
    negative_marking: bool = False
    negative_marks_per_wrong: Decimal = Field(
        default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    shuffle_questions: bool = False
    shuffle_options: bool = False
    result_release: ResultRelease = ResultRelease.INSTANT
    show_correct_answers: bool = True
    max_attempts: int = Field(default=1, ge=1, le=10)
    max_tab_switches: int | None = Field(default=None, ge=0, le=50)

    @model_validator(mode="after")
    def _check(self) -> "ExamWrite":
        if self.ends_at <= self.starts_at:
            raise ValueError("The end time must be after the start time")
        if self.ends_at - self.starts_at < timedelta(minutes=self.duration_minutes):
            raise ValueError("The test window must be at least as long as the duration")
        if self.negative_marking and self.negative_marks_per_wrong <= 0:
            raise ValueError("Enter the marks deducted for each wrong answer")
        if not self.negative_marking:
            self.negative_marks_per_wrong = Decimal("0")
        self.chapter = self.chapter or None
        self.instructions = self.instructions or None
        return self


class ExamSettings(BaseModel):
    title: str
    subject: str
    chapter: str | None
    instructions: str | None
    duration_minutes: int
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    total_marks: Decimal
    pass_marks: Decimal
    negative_marking: bool
    negative_marks_per_wrong: Decimal
    shuffle_questions: bool
    shuffle_options: bool
    result_release: ResultRelease
    show_correct_answers: bool
    max_attempts: int
    max_tab_switches: int | None


class ExamSummary(ExamSettings):
    id: int
    status: ExamStatus  # as of now (time-based steps applied)
    question_count: int
    assigned_count: int
    attempt_count: int
    pending_evaluation: int  # submitted attempts waiting for the teacher's marks
    has_question_paper: bool
    question_paper_name: str | None
    removed: bool
    removed_reason: str | None
    published_at: UTCDateTime | None
    results_published_at: UTCDateTime | None
    created_at: UTCDateTime


class ExamDetail(ExamSummary):
    questions: list[QuestionRead]
    editable: bool  # settings and questions can still change (before the test opens)
    can_publish_results: bool


class AdminExamRow(ExamSummary):
    teacher_id: int
    teacher_name: str
    average_percentage: float | None


class QuestionIds(BaseModel):
    question_ids: list[int] = Field(max_length=300)


class AssignRequest(BaseModel):
    audience: Audience


class AssignResult(BaseModel):
    exam: ExamDetail
    newly_assigned: int


class AssignedStudent(BaseModel):
    id: int
    name: str
    email: str


class RemoveRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


# --- Taking a test (student) ---


class StudentExamCard(BaseModel):
    id: int
    title: str
    subject: str
    chapter: str | None
    teacher_name: str
    status: ExamStatus
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    duration_minutes: int
    total_marks: Decimal
    pass_marks: Decimal
    question_count: int
    attempts_used: int
    max_attempts: int
    in_progress_attempt_id: int | None
    latest_attempt_id: int | None
    result_visible: bool
    best_score: Decimal | None
    best_percentage: float | None
    passed: bool | None


class ExamOverview(StudentExamCard):
    """The instructions page. No questions here."""

    instructions: str | None
    negative_marking: bool
    negative_marks_per_wrong: Decimal
    result_release: ResultRelease
    show_correct_answers: bool
    max_tab_switches: int | None
    has_question_paper: bool
    can_start: bool
    blocked_reason: str | None


class AttemptOption(BaseModel):
    id: int
    text: str


class AttemptQuestion(BaseModel):
    """A question as a student sees it during the test: never the answer or explanation."""

    id: int
    number: int
    type: QuestionType
    text: str
    has_image: bool
    marks: Decimal
    options: list[AttemptOption]


class AnswerState(BaseModel):
    question_id: int
    selected_option_ids: list[int]
    text_answer: str | None
    file_name: str | None
    marked_for_review: bool


class AttemptState(BaseModel):
    attempt_id: int
    exam_id: int
    exam_title: str
    subject: str
    status: AttemptStatus
    attempt_number: int
    started_at: UTCDateTime
    deadline_at: UTCDateTime
    server_now: UTCDateTime
    remaining_seconds: int
    tab_switch_count: int
    max_tab_switches: int | None
    questions: list[AttemptQuestion]
    answers: list[AnswerState]


class AnswerWrite(BaseModel):
    """Send only what changed. Auto-saved by the exam screen."""

    selected_option_ids: list[int] | None = Field(default=None, max_length=10)
    text_answer: str | None = Field(default=None, max_length=10000)
    marked_for_review: bool | None = None


class TabSwitchResult(BaseModel):
    tab_switch_count: int
    max_tab_switches: int | None
    submitted: bool


class SubmitResult(BaseModel):
    attempt_id: int
    status: AttemptStatus
    result_visible: bool


# --- Results ---

ReviewOutcome = Literal["correct", "wrong", "unanswered", "pending"]


class ReviewOption(BaseModel):
    id: int
    text: str
    selected: bool
    is_correct: bool | None  # None when correct answers are hidden


class ReviewItem(BaseModel):
    number: int
    question_id: int
    answer_id: int | None
    type: QuestionType
    text: str
    has_image: bool
    marks: Decimal
    options: list[ReviewOption]
    text_answer: str | None
    file_name: str | None
    outcome: ReviewOutcome
    marks_awarded: Decimal | None
    accepted_answers: list[str] | None  # fill-in-the-blank, when correct answers are shown
    explanation: str | None
    teacher_comment: str | None


class AttemptBrief(BaseModel):
    attempt_id: int
    attempt_number: int
    status: AttemptStatus
    submitted_at: UTCDateTime | None
    score: Decimal | None
    result_visible: bool


class AttemptResult(BaseModel):
    attempt_id: int
    exam_id: int
    exam_title: str
    subject: str
    teacher_name: str
    student_id: int
    student_name: str
    attempt_number: int
    status: AttemptStatus
    submit_reason: SubmitReason | None
    result_visible: bool
    message: str | None  # why the result is not shown yet
    score: Decimal | None
    total_marks: Decimal
    pass_marks: Decimal
    percentage: float | None
    passed: bool | None
    correct_count: int | None
    wrong_count: int | None
    unanswered_count: int | None
    time_taken_seconds: int | None
    rank: int | None
    ranked_students: int | None
    started_at: UTCDateTime
    submitted_at: UTCDateTime | None
    tab_switch_count: int
    show_correct_answers: bool
    review: list[ReviewItem]
    attempts: list[AttemptBrief]


class EvaluationItem(BaseModel):
    answer_id: int
    attempt_id: int
    exam_id: int
    exam_title: str
    student_id: int
    student_name: str
    question_id: int
    question_text: str
    question_type: QuestionType
    max_marks: Decimal
    text_answer: str | None
    file_name: str | None
    marks_awarded: Decimal | None
    teacher_comment: str | None
    submitted_at: UTCDateTime | None


class GradeRequest(BaseModel):
    marks: Decimal = Field(ge=0, le=1000, max_digits=6, decimal_places=2)
    comment: str | None = Field(default=None, max_length=2000)


class GradeResult(BaseModel):
    answer_id: int
    marks_awarded: Decimal
    attempt_id: int
    attempt_status: AttemptStatus
    attempt_score: Decimal | None


class AnalysisSummary(BaseModel):
    assigned: int
    attempted: int
    evaluated: int
    awaiting_evaluation: int
    average_score: Decimal | None
    highest_score: Decimal | None
    lowest_score: Decimal | None
    average_percentage: float | None
    pass_percentage: float | None


StudentProgressStatus = Literal["not_attempted", "in_progress", "awaiting_evaluation", "evaluated"]


class StudentResultRow(BaseModel):
    student_id: int
    name: str
    email: str
    attempts_used: int
    status: StudentProgressStatus
    attempt_id: int | None  # the best evaluated attempt, else the latest
    score: Decimal | None
    percentage: float | None
    passed: bool | None
    rank: int | None
    time_taken_seconds: int | None
    submitted_at: UTCDateTime | None
    tab_switch_count: int | None


class QuestionStat(BaseModel):
    question_id: int
    number: int
    text: str
    type: QuestionType
    marks: Decimal
    correct: int
    wrong: int
    unanswered: int
    pending: int
    percent_wrong: float | None  # difficulty: share of evaluated students who answered wrong


class ExamAnalysis(BaseModel):
    exam: ExamSummary
    summary: AnalysisSummary
    students: list[StudentResultRow]
    questions: list[QuestionStat]


class ProgressPoint(BaseModel):
    exam_id: int
    title: str
    subject: str
    date: UTCDateTime
    score: Decimal
    total_marks: Decimal
    percentage: float
    passed: bool


class SubjectPerformance(BaseModel):
    subject: str
    tests: int
    average_percentage: float
    best_percentage: float


class Progress(BaseModel):
    points: list[ProgressPoint]
    subjects: list[SubjectPerformance]
