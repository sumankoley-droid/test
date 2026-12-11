from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.clock import local_today
from tests.factories import (
    API,
    auth,
    booking_payload,
    complete_teacher_profile,
    register_student,
    register_teacher,
)


def test_full_booking_flow_with_contact_sharing_and_review(
    client: TestClient, approved_teacher: dict
) -> None:
    student = register_student(client)
    teacher = approved_teacher["token"]

    booking = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    ).json()
    assert booking["status"] == "pending"
    assert booking["contact"] is None

    duplicate = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    )
    assert duplicate.status_code == 409

    requests = client.get(f"{API}/bookings", headers=auth(teacher)).json()
    assert requests["total"] == 1
    assert requests["items"][0]["contact"] is None

    accepted = client.post(
        f"{API}/bookings/{booking['id']}/accept",
        json={"note": "See you Monday"},
        headers=auth(teacher),
    ).json()
    assert accepted["status"] == "accepted"
    assert accepted["fee_amount"] == "2500.00"
    assert accepted["contact"]["email"] == "student@example.com"

    mine = client.get(f"{API}/bookings/{booking['id']}", headers=auth(student)).json()
    assert mine["contact"]["email"] == "teacher@example.com"

    review = {"booking_id": booking["id"], "rating": 5, "comment": "Excellent"}
    assert client.post(f"{API}/reviews", json=review, headers=auth(student)).status_code == 400

    completed = client.post(
        f"{API}/bookings/{booking['id']}/complete", headers=auth(teacher)
    ).json()
    assert completed["status"] == "completed"

    assert client.post(f"{API}/reviews", json=review, headers=auth(student)).status_code == 201
    assert client.post(f"{API}/reviews", json=review, headers=auth(student)).status_code == 409

    tutor = client.get(f"{API}/teachers/{approved_teacher['id']}").json()
    assert float(tutor["rating_avg"]) == 5.0 and tutor["rating_count"] == 1
    reviews = client.get(f"{API}/reviews", params={"teacher_id": approved_teacher["id"]}).json()
    assert reviews["items"][0]["student_name"] == "Asha Roy"

    unread = client.get(f"{API}/notifications/unread-count", headers=auth(student)).json()
    assert unread["unread"] == 3  # accepted, completed, certificate issued


def test_booking_rules(client: TestClient, approved_teacher: dict) -> None:
    student = register_student(client)
    yesterday = (local_today() - timedelta(days=1)).isoformat()
    cases = [
        booking_payload(approved_teacher["id"], start_date=yesterday),
        booking_payload(approved_teacher["id"], subject="Chemistry"),
        booking_payload(999),
    ]
    codes = [
        client.post(f"{API}/bookings", json=c, headers=auth(student)).status_code for c in cases
    ]
    assert codes == [400, 400, 404]


def test_status_flow_is_enforced(client: TestClient, approved_teacher: dict) -> None:
    student = register_student(client)
    booking = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    ).json()

    early = client.post(
        f"{API}/bookings/{booking['id']}/complete", headers=auth(approved_teacher["token"])
    )
    assert early.status_code == 400
    assert early.json()["error"]["code"] == "invalid_status"

    cancelled = client.post(
        f"{API}/bookings/{booking['id']}/cancel", json={}, headers=auth(student)
    )
    assert cancelled.json()["status"] == "cancelled"
    # A cancelled booking is no longer active, so the student can book again.
    again = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    )
    assert again.status_code == 201


def test_teacher_cannot_touch_another_teachers_booking(
    client: TestClient, admin_token: str, approved_teacher: dict
) -> None:
    student = register_student(client)
    booking = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    ).json()

    other = register_teacher(client, email="other@example.com")
    profile = complete_teacher_profile(client, other)
    client.post(f"{API}/admin/teachers/{profile['id']}/approve", headers=auth(admin_token))

    response = client.post(f"{API}/bookings/{booking['id']}/accept", json={}, headers=auth(other))
    assert response.status_code == 404


def test_admin_dashboard_counts(
    client: TestClient, admin_token: str, approved_teacher: dict
) -> None:
    student = register_student(client)
    client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    )
    stats = client.get(f"{API}/admin/dashboard", headers=auth(admin_token)).json()
    assert stats == {
        "pending_teachers": 0,
        "approved_teachers": 1,
        "students": 1,
        "active_bookings": 1,
        "total_bookings": 1,
    }
