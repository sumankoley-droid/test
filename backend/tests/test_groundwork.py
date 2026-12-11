"""Shared building blocks: platform settings, batches, teacher's students, outbox, jobs."""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.jobs.registry import load_jobs, run_job
from app.modules.notifications.models import Channel, DeliveryStatus, OutboundMessage
from tests.factories import (
    API,
    auth,
    book_and_accept,
    register_student,
    session_factory_for,
    student_id,
)


def test_admin_settings_validate_and_persist(client: TestClient, admin_token: str) -> None:
    settings_list = client.get(f"{API}/admin/settings", headers=auth(admin_token)).json()
    by_key = {s["key"]: s for s in settings_list}
    assert by_key["commission.tuition_percent"]["value"] == 10

    bad = client.put(
        f"{API}/admin/settings",
        json={"values": {"commission.tuition_percent": 150}},
        headers=auth(admin_token),
    )
    assert bad.status_code == 400
    unknown = client.put(
        f"{API}/admin/settings", json={"values": {"nope": 1}}, headers=auth(admin_token)
    )
    assert unknown.status_code == 400

    saved = client.put(
        f"{API}/admin/settings",
        json={"values": {"commission.tuition_percent": 12.5, "gst.enabled": True}},
        headers=auth(admin_token),
    ).json()
    by_key = {s["key"]: s for s in saved}
    assert by_key["commission.tuition_percent"]["value"] == 12.5
    assert by_key["gst.enabled"]["value"] is True


def test_settings_are_admin_only(client: TestClient, approved_teacher: dict) -> None:
    response = client.get(f"{API}/admin/settings", headers=auth(approved_teacher["token"]))
    assert response.status_code == 403


def test_teacher_students_and_batches(client: TestClient, approved_teacher: dict) -> None:
    asha = register_student(client, email="asha@example.com")
    ravi = register_student(client, email="ravi@example.com")
    book_and_accept(client, asha, approved_teacher)
    # Ravi's request stays pending, so he is not one of the teacher's students yet.
    client.post(
        f"{API}/bookings",
        json={
            "teacher_id": approved_teacher["id"],
            "subject": "Maths",
            "class_level": "10",
            "mode": "online",
            "preferred_days": ["mon"],
            "preferred_time": "5 PM",
            "start_date": "2099-01-01",
        },
        headers=auth(ravi),
    )
    teacher = auth(approved_teacher["token"])

    students = client.get(f"{API}/teachers/me/students", headers=teacher).json()
    assert [s["email"] for s in students] == ["asha@example.com"]

    asha_id, ravi_id = student_id(client, asha), student_id(client, ravi)
    created = client.post(
        f"{API}/batches", json={"name": "Class 10 Maths", "student_ids": [asha_id]}, headers=teacher
    )
    assert created.status_code == 201
    assert [s["id"] for s in created.json()["students"]] == [asha_id]

    not_mine = client.post(
        f"{API}/batches", json={"name": "Other", "student_ids": [ravi_id]}, headers=teacher
    )
    assert not_mine.status_code == 400
    duplicate = client.post(
        f"{API}/batches", json={"name": "Class 10 Maths", "student_ids": []}, headers=teacher
    )
    assert duplicate.status_code == 409

    batch_id = created.json()["id"]
    renamed = client.put(
        f"{API}/batches/{batch_id}",
        json={"name": "Board batch", "student_ids": []},
        headers=teacher,
    ).json()
    assert renamed["name"] == "Board batch" and renamed["students"] == []
    assert client.delete(f"{API}/batches/{batch_id}", headers=teacher).status_code == 204
    assert client.get(f"{API}/batches", headers=teacher).json() == []


def test_notifications_queue_email_and_sms_when_enabled(
    client: TestClient, approved_teacher: dict, db: Session, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(settings, "sms_provider", "console")
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.modules.notifications.channels.send_email",
        lambda to, subject, body: sent.append((to, subject)),
    )

    student = register_student(client)
    book_and_accept(client, student, approved_teacher)  # notifies the teacher, then the student

    queued = db.scalars(
        select(OutboundMessage).where(OutboundMessage.channel == Channel.EMAIL)
    ).all()
    assert {m.recipient for m in queued} == {"teacher@example.com", "student@example.com"}
    assert all(m.status == DeliveryStatus.PENDING for m in queued)

    job = load_jobs()["deliver-messages"]
    assert run_job(job, datetime(2026, 1, 1), session_factory_for(db))
    db.expire_all()
    assert all(m.status == DeliveryStatus.SENT for m in db.scalars(select(OutboundMessage)))
    assert ("student@example.com", "Booking accepted") in sent


def test_failed_delivery_is_retried_then_given_up(
    client: TestClient, approved_teacher: dict, db: Session, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")

    def broken(to: str, subject: str, body: str) -> None:
        raise OSError("connection refused")

    monkeypatch.setattr("app.modules.notifications.channels.send_email", broken)
    student = register_student(client)
    book_and_accept(client, student, approved_teacher)

    from app.modules.notifications.channels import MAX_ATTEMPTS, deliver_pending

    for _ in range(MAX_ATTEMPTS):
        deliver_pending(db)
    messages = db.scalars(select(OutboundMessage)).all()
    assert messages and all(m.status == DeliveryStatus.FAILED for m in messages)
    assert all(m.last_error == "connection refused" for m in messages)


def test_every_job_module_loads(client: TestClient) -> None:
    jobs = load_jobs()
    assert "deliver-messages" in jobs
