"""Helpers for the classes and attendance tests."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from tests.factories import API, auth, book_and_accept, register_student, student_id

MEET_LINK = "https://meet.google.com/abc-defg-hij"
ZOOM_LINK = "https://us02web.zoom.us/j/1234567890?pwd=abc123"


def real_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def class_start(hours_ahead: float = 2) -> datetime:
    """A start time in the future, on a whole minute (naive UTC)."""
    return (real_now() + timedelta(hours=hours_ahead)).replace(second=0, microsecond=0)


def iso(value: datetime) -> str:
    return value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")


def parse_iso(value: str) -> datetime:
    """An API timestamp ("...Z") back to naive UTC."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def set_now(monkeypatch: pytest.MonkeyPatch, value: datetime) -> None:
    """Move the clock the classes and attendance services read."""
    monkeypatch.setattr(clock, "utcnow", lambda: value)


def add_students(client: TestClient, teacher: dict, *emails: str) -> list[dict]:
    """Students with an accepted booking with `teacher`: [{"token", "id", "email"}]."""
    students = []
    for email in emails:
        token = register_student(client, email=email)
        book_and_accept(client, token, teacher)
        students.append({"token": token, "id": student_id(client, token), "email": email})
    return students


def schedule(
    client: TestClient,
    teacher_token: str,
    starts_at: datetime,
    student_ids: list[int],
    **overrides: Any,
):
    body = {
        "title": "Algebra revision",
        "subject": "Maths",
        "starts_at": iso(starts_at),
        "duration_minutes": 60,
        "platform": "google_meet",
        "meeting_url": MEET_LINK,
        "audience": {"student_ids": student_ids},
    } | overrides
    return client.post(f"{API}/classes", json=body, headers=auth(teacher_token))


def schedule_one(
    client: TestClient,
    teacher_token: str,
    starts_at: datetime,
    student_ids: list[int],
    **overrides: Any,
) -> dict:
    response = schedule(client, teacher_token, starts_at, student_ids, **overrides)
    assert response.status_code == 201, response.text
    return response.json()[0]
