"""Helpers that drive the API the way a real client would."""

from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import local_today

PASSWORD = "Str0ng-pass!"
API = "/api/v1"


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register_student(client: TestClient, email: str = "student@example.com") -> str:
    response = client.post(
        f"{API}/auth/register/student",
        json={"name": "Asha Roy", "email": email, "phone": "98765 43210", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def register_teacher(client: TestClient, email: str = "teacher@example.com") -> str:
    response = client.post(
        f"{API}/auth/register/teacher",
        json={"name": "Ravi Sen", "email": email, "phone": "9123456780", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def complete_teacher_profile(client: TestClient, token: str, **overrides: Any) -> dict:
    body = {
        "subjects": ["Maths", "Physics"],
        "classes": ["Class 10 CBSE"],
        "qualification": "M.Sc. Mathematics",
        "experience_years": 5,
        "monthly_fee": "2500.00",
        "mode": "both",
        "city": "Kolkata",
        "area": "Salt Lake",
        "bio": "Board exam specialist.",
    } | overrides
    response = client.put(f"{API}/teachers/me/profile", json=body, headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def booking_payload(teacher_id: int, **overrides: Any) -> dict:
    return {
        "teacher_id": teacher_id,
        "subject": "Maths",
        "class_level": "Class 10 CBSE",
        "mode": "online",
        "preferred_days": ["mon", "wed"],
        "preferred_time": "5 PM - 6 PM",
        "start_date": (local_today() + timedelta(days=3)).isoformat(),
        "message": "Need help with algebra.",
    } | overrides


def make_approved_teacher(
    client: TestClient, admin_token: str, email: str = "teacher2@example.com", **profile: Any
) -> dict:
    """Register, complete and approve a teacher. Returns {"token", "id"} (id = profile id)."""
    token = register_teacher(client, email=email)
    profile_data = complete_teacher_profile(client, token, **profile)
    response = client.post(
        f"{API}/admin/teachers/{profile_data['id']}/approve", headers=auth(admin_token)
    )
    assert response.status_code == 200, response.text
    return {"token": token, "id": profile_data["id"]}


def book_and_accept(
    client: TestClient, student_token: str, teacher: dict, **overrides: Any
) -> dict:
    """A student books `teacher` ({"token", "id"}) and the teacher accepts. Returns the booking."""
    response = client.post(
        f"{API}/bookings",
        json=booking_payload(teacher["id"], **overrides),
        headers=auth(student_token),
    )
    assert response.status_code == 201, response.text
    booking_id = response.json()["id"]
    response = client.post(
        f"{API}/bookings/{booking_id}/accept", json={}, headers=auth(teacher["token"])
    )
    assert response.status_code == 200, response.text
    return response.json()


def student_id(client: TestClient, token: str) -> int:
    return client.get(f"{API}/users/me", headers=auth(token)).json()["id"]


def session_factory_for(db: Session) -> sessionmaker[Session]:
    """A session factory on the test database, for code that opens its own sessions (jobs)."""
    return sessionmaker(bind=db.get_bind(), autoflush=False, expire_on_commit=False)
