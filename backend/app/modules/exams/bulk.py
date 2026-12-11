"""Bulk question upload (Section 6.1): an Excel or CSV template, checked row by row.

The preview never saves anything. The teacher reviews the errors, then the browser sends the
valid rows back as JSON to POST /questions/bulk, where they are validated again and saved.
"""

import csv
import io
import re
from decimal import Decimal, InvalidOperation

from fastapi import UploadFile
from fastapi.responses import Response
from pydantic import ValidationError

from app.core.excel import read_table, xlsx_response
from app.core.exceptions import RuleViolation
from app.modules.exams.models import QuestionType
from app.modules.exams.schemas import BulkPreview, BulkRow, QuestionWrite

TEMPLATE_HEADERS = [
    "Subject",
    "Chapter",
    "Question",
    "Type",
    "Option A",
    "Option B",
    "Option C",
    "Option D",
    "Correct Answer",
    "Marks",
    "Explanation",
]
REQUIRED = ("Question", "Type", "Marks")
LETTERS = ("A", "B", "C", "D")

EXAMPLE_ROWS = [
    ["Maths", "Algebra", "What is 2 + 3?", "MCQ", "4", "5", "6", "7", "B", "2", "2 + 3 = 5"],
    ["Maths", "Algebra", "Which are prime?", "MCQ multiple", "2", "4", "5", "9", "A, C", "2", ""],
    [
        "Science",
        "Light",
        "Light travels faster than sound.",
        "True/False",
        "",
        "",
        "",
        "",
        "True",
        "1",
        "",
    ],
    [
        "Geography",
        "",
        "The capital of India is ____.",
        "Fill in the blank",
        "",
        "",
        "",
        "",
        "New Delhi | Delhi",
        "1",
        "",
    ],
    [
        "Maths",
        "Geometry",
        "Prove that the angles of a triangle add up to 180°.",
        "Long answer",
        "",
        "",
        "",
        "",
        "",
        "5",
        "",
    ],
]

_TYPES: dict[str, QuestionType] = {}
for _type, _names in {
    QuestionType.MCQ_SINGLE: [
        "mcq",
        "mcq single",
        "mcq (single)",
        "single",
        "single choice",
        "mcq single correct",
    ],
    QuestionType.MCQ_MULTIPLE: [
        "mcq multiple",
        "mcq (multiple)",
        "multiple",
        "multiple choice",
        "mcq multiple correct",
    ],
    QuestionType.TRUE_FALSE: ["true/false", "true false", "tf", "t/f"],
    QuestionType.FILL_BLANK: [
        "fill in the blank",
        "fill blank",
        "fill in blank",
        "one word",
        "fill in the blank / one word",
    ],
    QuestionType.SHORT_ANSWER: ["short", "short answer"],
    QuestionType.LONG_ANSWER: ["long", "long answer"],
    QuestionType.FILE_UPLOAD: ["file", "file upload", "file answer"],
}.items():
    for _name in [*_names, _type.value, _type.value.replace("_", " ")]:
        _TYPES[_name] = _type


def _key(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", header.lower())


_HEADER_BY_KEY = {_key(h): h for h in TEMPLATE_HEADERS}


def template(file_format: str) -> Response:
    if file_format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(TEMPLATE_HEADERS)
        writer.writerows(EXAMPLE_ROWS)
        return Response(
            content=buffer.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="question-template.csv"'},
        )
    return xlsx_response("question-template", TEMPLATE_HEADERS, EXAMPLE_ROWS)


def _error_text(error: dict) -> str:
    message = str(error.get("msg", "Invalid value")).removeprefix("Value error, ")
    field = ".".join(str(p) for p in error.get("loc", ()) if not isinstance(p, int))
    return f"{field}: {message}" if field else message


def _row_to_data(values: dict[str, str], default_subject: str | None) -> tuple[dict, list[str]]:
    errors: list[str] = []
    type_text = values.get("Type", "").strip().casefold()
    question_type = _TYPES.get(" ".join(type_text.split()))
    if question_type is None:
        errors.append(
            f'Unknown type "{values.get("Type", "")}"' if type_text else "Type is missing"
        )

    try:
        marks = Decimal(values.get("Marks", "").strip())
    except InvalidOperation:
        marks = None
        errors.append("Marks must be a number")

    data: dict = {
        "subject": values.get("Subject", "").strip() or (default_subject or ""),
        "chapter": values.get("Chapter", "").strip() or None,
        "type": question_type,
        "text": values.get("Question", ""),
        "marks": marks,
        "explanation": values.get("Explanation", "").strip() or None,
        "options": [],
        "accepted_answers": [],
    }
    if not data["subject"]:
        errors.append("Subject is missing")
    correct = values.get("Correct Answer", "").strip()

    if question_type in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTIPLE):
        options = [(letter, values.get(f"Option {letter}", "").strip()) for letter in LETTERS]
        options = [(letter, text) for letter, text in options if text]
        chosen = {part.upper() for part in re.split(r"[\s,;/|]+", correct) if part}
        unknown = chosen - {letter for letter, _ in options}
        if not chosen:
            errors.append("Correct Answer is missing (use the option letter, e.g. B)")
        elif unknown:
            errors.append(
                f"Correct Answer refers to an empty or unknown option: {', '.join(sorted(unknown))}"
            )
        data["options"] = [
            {"text": text, "is_correct": letter in chosen} for letter, text in options
        ]
    elif question_type == QuestionType.TRUE_FALSE:
        answer = correct.casefold()
        if answer not in ("true", "false", "t", "f"):
            errors.append("Correct Answer must be True or False")
        is_true = answer in ("true", "t")
        data["options"] = [
            {"text": "True", "is_correct": is_true},
            {"text": "False", "is_correct": not is_true},
        ]
    elif question_type == QuestionType.FILL_BLANK:
        data["accepted_answers"] = [a.strip() for a in re.split(r"[|;]", correct) if a.strip()]
    return data, errors


def preview(upload: UploadFile, default_subject: str | None = None) -> BulkPreview:
    table = read_table(upload, max_rows=500)
    if not table:
        raise RuleViolation("The file has a header row but no questions")
    present = {_key(h) for h in table[0]}
    missing = [h for h in REQUIRED if _key(h) not in present]
    if missing:
        raise RuleViolation(
            f"Missing columns: {', '.join(missing)}. Download the template to see the layout."
        )

    rows: list[BulkRow] = []
    for number, raw in enumerate(table, start=2):
        values = {}
        for header, value in raw.items():
            canonical = _HEADER_BY_KEY.get(_key(header))
            if canonical:
                values[canonical] = value
        data, errors = _row_to_data(values, default_subject)
        question = None
        if not errors:
            try:
                question = QuestionWrite.model_validate(data)
            except ValidationError as exc:
                errors = [_error_text(e) for e in exc.errors()]
        rows.append(BulkRow(row=number, question=question, errors=errors, values=values))
    valid = sum(1 for r in rows if r.question is not None)
    return BulkPreview(rows=rows, valid=valid, invalid=len(rows) - valid)
