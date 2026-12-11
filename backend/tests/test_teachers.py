from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification
from tests.factories import (
    API,
    PASSWORD,
    auth,
    booking_payload,
    complete_teacher_profile,
    register_student,
    register_teacher,
)


def test_pending_teacher_is_hidden_until_approved(client: TestClient, admin_token: str) -> None:
    token = register_teacher(client)
    profile = complete_teacher_profile(client, token)
    assert profile["status"] == "pending"
    assert client.get(f"{API}/teachers").json()["total"] == 0
    assert client.get(f"{API}/teachers/{profile['id']}").status_code == 404

    approved = client.post(
        f"{API}/admin/teachers/{profile['id']}/approve", headers=auth(admin_token)
    )
    assert approved.json()["status"] == "approved"

    results = client.get(
        f"{API}/teachers", params={"subject": "maths", "city": "kolkata", "mode": "online"}
    ).json()
    assert results["total"] == 1
    tutor = results["items"][0]
    assert tutor["subjects"] == ["Maths", "Physics"]
    assert "email" not in tutor and "phone" not in tutor


def test_search_filters_exclude_non_matching(client: TestClient, approved_teacher: dict) -> None:
    for params in ({"subject": "Chemistry"}, {"city": "Delhi"}, {"max_fee": "1000"}):
        assert client.get(f"{API}/teachers", params=params).json()["total"] == 0


def test_incomplete_profile_cannot_be_approved(client: TestClient, admin_token: str) -> None:
    token = register_teacher(client)
    profile = client.get(f"{API}/teachers/me/profile", headers=auth(token)).json()
    assert profile["is_profile_complete"] is False
    response = client.post(
        f"{API}/admin/teachers/{profile['id']}/approve", headers=auth(admin_token)
    )
    assert response.status_code == 400


def test_rejection_needs_a_reason_and_an_edit_resubmits(
    client: TestClient, admin_token: str
) -> None:
    token = register_teacher(client)
    profile = complete_teacher_profile(client, token)
    url = f"{API}/admin/teachers/{profile['id']}/reject"

    assert client.post(url, json={"reason": ""}, headers=auth(admin_token)).status_code == 422
    rejected = client.post(
        url, json={"reason": "Please upload your degree certificate."}, headers=auth(admin_token)
    ).json()
    assert rejected["status"] == "rejected"

    own = client.get(f"{API}/teachers/me/profile", headers=auth(token)).json()
    assert own["admin_note"] == "Please upload your degree certificate."
    assert complete_teacher_profile(client, token)["status"] == "pending"


def test_suspension_blocks_login_and_cancels_pending_bookings(
    client: TestClient, admin_token: str, approved_teacher: dict, db: Session
) -> None:
    student = register_student(client)
    booking = client.post(
        f"{API}/bookings", json=booking_payload(approved_teacher["id"]), headers=auth(student)
    ).json()

    suspend_url = f"{API}/admin/teachers/{approved_teacher['id']}/suspend"
    suspended = client.post(
        suspend_url, json={"reason": "Repeated complaints"}, headers=auth(admin_token)
    )
    assert suspended.json()["status"] == "suspended"

    login = client.post(
        f"{API}/auth/login", json={"email": "teacher@example.com", "password": PASSWORD}
    )
    assert login.status_code == 403
    assert client.get(f"{API}/users/me", headers=auth(approved_teacher["token"])).status_code == 403
    assert client.get(f"{API}/teachers/{approved_teacher['id']}").status_code == 404
    cancelled = client.get(f"{API}/bookings/{booking['id']}", headers=auth(student)).json()
    assert cancelled["status"] == "cancelled"
    titles = db.scalars(select(Notification.title)).all()
    assert "Profile suspended" in titles  # reaches the teacher by email/SMS

    client.post(
        f"{API}/admin/teachers/{approved_teacher['id']}/reinstate", headers=auth(admin_token)
    )
    login = client.post(
        f"{API}/auth/login", json={"email": "teacher@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200


def test_document_upload_checks_content_and_admin_can_view(
    client: TestClient, admin_token: str
) -> None:
    token = register_teacher(client)
    pdf = b"%PDF-1.4 degree certificate"
    url = f"{API}/teachers/me/documents"

    uploaded = client.post(
        url,
        data={"kind": "certificate"},
        files={"file": ("degree.pdf", pdf, "application/pdf")},
        headers=auth(token),
    )
    assert uploaded.status_code == 201, uploaded.text

    fake = client.post(
        url,
        data={"kind": "id_proof"},
        files={"file": ("id.pdf", b"MZ not a pdf", "application/pdf")},
        headers=auth(token),
    )
    assert fake.status_code == 400

    profile = client.get(f"{API}/teachers/me/profile", headers=auth(token)).json()
    assert [d["original_name"] for d in profile["documents"]] == ["degree.pdf"]

    doc_id = uploaded.json()["id"]
    download = client.get(
        f"{API}/admin/teachers/{profile['id']}/documents/{doc_id}", headers=auth(admin_token)
    )
    assert download.status_code == 200
    assert download.content == pdf
    assert (
        client.get(
            f"{API}/admin/teachers/{profile['id']}/documents/{doc_id}", headers=auth(token)
        ).status_code
        == 403
    )
