"""Helpers for the exam tests: question payloads, test settings and a published test."""

from datetime import datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.modules.exams.models import Exam, ExamAttempt
from tests.factories import API, auth


def iso(value: datetime) -> str:
    return value.replace(microsecond=0).isoformat() + "Z"


def mcq(**overrides: Any) -> dict:
    return {
        "subject": "Maths",
        "chapter": "Algebra",
        "type": "mcq_single",
        "text": "What is 2 + 3?",
        "marks": "2",
        "explanation": "Two plus three is five.",
        "options": [
            {"text": "4", "is_correct": False},
            {"text": "5", "is_correct": True},
            {"text": "6", "is_correct": False},
        ],
    } | overrides


def multi(**overrides: Any) -> dict:
    return {
        "subject": "Maths",
        "type": "mcq_multiple",
        "text": "Which numbers are prime?",
        "marks": "2",
        "options": [
            {"text": "2", "is_correct": True},
            {"text": "4", "is_correct": False},
            {"text": "5", "is_correct": True},
        ],
    } | overrides


def true_false(answer: bool = True, **overrides: Any) -> dict:
    return {
        "subject": "Science",
        "type": "true_false",
        "text": "Light travels faster than sound.",
        "marks": "1",
        "options": [
            {"text": "True", "is_correct": answer},
            {"text": "False", "is_correct": not answer},
        ],
    } | overrides


def fill(**overrides: Any) -> dict:
    return {
        "subject": "Geography",
        "type": "fill_blank",
        "text": "The capital of India is ____.",
        "marks": "1",
        "accepted_answers": ["New Delhi", "Delhi"],
    } | overrides


def long_answer(**overrides: Any) -> dict:
    return {
        "subject": "Maths",
        "type": "long_answer",
        "text": "Prove that the angles of a triangle add up to 180 degrees.",
        "marks": "5",
    } | overrides


def file_question(**overrides: Any) -> dict:
    return {
        "subject": "Maths",
        "type": "file_upload",
        "text": "Upload a photo of your working.",
        "marks": "3",
    } | overrides


def create_question(client: TestClient, token: str, body: dict) -> dict:
    response = client.post(f"{API}/questions", json=body, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


def exam_payload(**overrides: Any) -> dict:
    now = utcnow()
    return {
        "title": "Unit test 1",
        "subject": "Maths",
        "chapter": "Algebra",
        "instructions": "Answer every question.",
        "duration_minutes": 30,
        "starts_at": iso(now - timedelta(minutes=5)),
        "ends_at": iso(now + timedelta(hours=2)),
        "pass_marks": "2",
        "negative_marking": False,
        "negative_marks_per_wrong": "0",
        "shuffle_questions": False,
        "shuffle_options": False,
        "result_release": "instant",
        "show_correct_answers": True,
        "max_attempts": 1,
        "max_tab_switches": None,
    } | overrides


def create_exam(client: TestClient, token: str, question_ids: list[int], **settings: Any) -> dict:
    response = client.post(f"{API}/exams", json=exam_payload(**settings), headers=auth(token))
    assert response.status_code == 201, response.text
    exam_id = response.json()["id"]
    response = client.put(
        f"{API}/exams/{exam_id}/questions", json={"question_ids": question_ids}, headers=auth(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


def assign(client: TestClient, token: str, exam_id: int, **audience: Any) -> dict:
    body = {"audience": audience or {"all_students": True}}
    response = client.post(f"{API}/exams/{exam_id}/assign", json=body, headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def published_exam(
    client: TestClient, teacher_token: str, questions: list[dict], **settings: Any
) -> tuple[dict, list[dict]]:
    """Create the questions, a test with them, and assign it to all the teacher's students."""
    created = [create_question(client, teacher_token, q) for q in questions]
    exam = create_exam(client, teacher_token, [q["id"] for q in created], **settings)
    assign(client, teacher_token, exam["id"])
    return exam, created


def start(client: TestClient, student_token: str, exam_id: int) -> dict:
    response = client.post(f"{API}/exams/{exam_id}/attempts", headers=auth(student_token))
    assert response.status_code == 201, response.text
    return response.json()


def option_id(state: dict, question_id: int, text: str) -> int:
    question = next(q for q in state["questions"] if q["id"] == question_id)
    return next(o["id"] for o in question["options"] if o["text"] == text)


def answer(client: TestClient, token: str, attempt_id: int, question_id: int, **body: Any) -> dict:
    response = client.put(
        f"{API}/exams/attempts/{attempt_id}/answers/{question_id}", json=body, headers=auth(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


def submit(client: TestClient, token: str, attempt_id: int) -> dict:
    response = client.post(f"{API}/exams/attempts/{attempt_id}/submit", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def set_exam(db: Session, exam_id: int, **fields: Any) -> None:
    """Move a test's clock (e.g. ends_at in the past) directly in the database."""
    db.expire_all()
    exam = db.get(Exam, exam_id)
    for name, value in fields.items():
        setattr(exam, name, value)
    db.commit()


def set_attempt(db: Session, attempt_id: int, **fields: Any) -> None:
    db.expire_all()
    attempt = db.get(ExamAttempt, attempt_id)
    for name, value in fields.items():
        setattr(attempt, name, value)
    db.commit()
