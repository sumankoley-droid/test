"""Attendance (Section 17) and the Section 12 checklist for it."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.attendance import service as attendance_service
from app.modules.classes import service as classes_service
from app.modules.integrations import meetings
from app.modules.notifications.models import Notification, OutboundMessage
from app.modules.users.models import User
from tests.classes_helpers import MEET_LINK, add_students, class_start, schedule_one, set_now
from tests.factories import API, auth, make_approved_teacher


def test_teacher_can_edit_for_48_hours_then_only_the_admin(
    client: TestClient,
    approved_teacher: dict,
    admin_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    teacher = auth(approved_teacher["token"])
    start = class_start()
    cls = schedule_one(client, approved_teacher["token"], start, [asha["id"]])
    url = f"{API}/attendance/classes/{cls['id']}"
    entry = lambda status: {"entries": [{"student_id": asha["id"], "status": status}]}  # noqa: E731

    set_now(monkeypatch, start - timedelta(minutes=5))
    early = client.put(url, json=entry("present"), headers=teacher)
    assert early.status_code == 400 and early.json()["error"]["code"] == "class_not_started"

    set_now(monkeypatch, start + timedelta(minutes=10))
    assert (
        client.put(url, json=entry("present"), headers=teacher).json()["entries"][0]["status"]
        == "present"
    )

    end = start + timedelta(minutes=60)
    set_now(monkeypatch, end + timedelta(hours=47))
    sheet = client.put(url, json=entry("late"), headers=teacher).json()
    assert sheet["entries"][0]["status"] == "late" and sheet["can_edit"] is True

    set_now(monkeypatch, end + timedelta(hours=49))
    closed = client.put(url, json=entry("absent"), headers=teacher)
    assert closed.status_code == 403 and closed.json()["error"]["code"] == "edit_window_closed"
    assert client.get(url, headers=teacher).json()["can_edit"] is False
    admin = client.put(url, json=entry("excused"), headers=auth(admin_token))
    assert admin.status_code == 200 and admin.json()["entries"][0]["status"] == "excused"

    log = client.get(f"{url}/changes", headers=auth(admin_token)).json()
    assert [(c["old_status"], c["new_status"]) for c in log] == [
        ("late", "excused"),
        ("present", "late"),
        (None, "present"),
    ]
    assert log[0]["changed_by_name"] == "Site Admin" and log[1]["changed_by_name"] == "Ravi Sen"

    outsider = make_approved_teacher(client, admin_token, email="other@example.com")
    assert client.get(url, headers=auth(outsider["token"])).status_code == 404
    assert client.get(url, headers=auth(asha["token"])).status_code == 403


def test_approved_leave_is_excused_and_does_not_lower_the_percentage(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    teacher = auth(approved_teacher["token"])
    student = auth(asha["token"])
    start = class_start()
    days = [
        schedule_one(client, approved_teacher["token"], start + timedelta(days=d), [asha["id"]])
        for d in range(3)
    ]
    third_day = classes_service.to_local(start + timedelta(days=2)).date().isoformat()

    by_class = client.post(
        f"{API}/leave-requests",
        json={"class_id": days[1]["id"], "reason": "Family function"},
        headers=student,
    )
    assert by_class.status_code == 201
    by_date = client.post(
        f"{API}/leave-requests",
        json={
            "teacher_id": approved_teacher["id"],
            "leave_date": third_day,
            "reason": "School exam day",
        },
        headers=student,
    )
    assert by_date.status_code == 201
    duplicate = client.post(
        f"{API}/leave-requests",
        json={"class_id": days[1]["id"], "reason": "Family function"},
        headers=student,
    )
    assert duplicate.status_code == 409
    teacher_titles = db.scalars(
        select(Notification.title).where(Notification.title == "Leave request")
    ).all()
    assert len(teacher_titles) == 2

    approved = client.post(
        f"{API}/leave-requests/{by_class.json()['id']}/approve",
        json={"note": "OK"},
        headers=teacher,
    )
    assert approved.json()["status"] == "approved"

    set_now(monkeypatch, start + timedelta(minutes=2))
    client.post(f"{API}/classes/{days[0]['id']}/join", headers=student)

    finished = start + timedelta(days=2, hours=2)
    set_now(monkeypatch, finished)
    attendance_service.finalize_due_classes(db, finished)
    db.commit()

    report = client.get(f"{API}/attendance/me", headers=student).json()
    assert report["overall"] == {
        "held": 3,
        "present": 1,
        "late": 0,
        "absent": 1,
        "excused": 1,
        "percent": 50.0,
    }

    # Approving the date leave after the class turns that Absent into Excused.
    client.post(f"{API}/leave-requests/{by_date.json()['id']}/approve", json={}, headers=teacher)
    report = client.get(f"{API}/attendance/me", headers=student).json()
    assert report["overall"]["excused"] == 2 and report["overall"]["percent"] == 100.0
    assert {d["status"] for d in report["days"]} <= {"present", "excused"}
    assert report["by_teacher"][0]["teacher_name"] == "Ravi Sen"
    assert report["monthly"][0]["summary"]["held"] >= 1

    students = client.get(f"{API}/attendance/teacher/students", headers=teacher).json()
    assert students[0]["summary"]["percent"] == 100.0 and students[0]["below_minimum"] is False


def test_leave_rules(client: TestClient, approved_teacher: dict, admin_token: str) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    cls = schedule_one(client, approved_teacher["token"], class_start(), [asha["id"]])
    other = make_approved_teacher(client, admin_token, email="other@example.com")

    not_invited = client.post(
        f"{API}/leave-requests",
        json={"class_id": cls["id"], "reason": "Unwell today"},
        headers=auth(ravi["token"]),
    )
    assert not_invited.status_code == 404
    past = client.post(
        f"{API}/leave-requests",
        json={
            "teacher_id": approved_teacher["id"],
            "leave_date": "2020-01-01",
            "reason": "Old date",
        },
        headers=auth(asha["token"]),
    )
    assert past.status_code == 400
    no_booking = client.post(
        f"{API}/leave-requests",
        json={"teacher_id": other["id"], "leave_date": "2099-01-01", "reason": "Not my teacher"},
        headers=auth(asha["token"]),
    )
    assert no_booking.status_code == 400
    both = client.post(
        f"{API}/leave-requests",
        json={
            "class_id": cls["id"],
            "teacher_id": approved_teacher["id"],
            "leave_date": "2099-01-01",
            "reason": "Both",
        },
        headers=auth(asha["token"]),
    )
    assert both.status_code == 422

    leave = client.post(
        f"{API}/leave-requests",
        json={"class_id": cls["id"], "reason": "Unwell today"},
        headers=auth(asha["token"]),
    ).json()
    assert (
        client.post(
            f"{API}/leave-requests/{leave['id']}/approve", json={}, headers=auth(other["token"])
        ).status_code
        == 404
    )
    listed = client.get(
        f"{API}/leave-requests",
        params={"status": "pending"},
        headers=auth(approved_teacher["token"]),
    ).json()
    assert listed["total"] == 1 and listed["items"][0]["class_title"] == "Algebra revision"

    withdrawn = client.post(
        f"{API}/leave-requests/{leave['id']}/cancel", headers=auth(asha["token"])
    )
    assert withdrawn.json()["status"] == "cancelled"
    late_decision = client.post(
        f"{API}/leave-requests/{leave['id']}/reject",
        json={},
        headers=auth(approved_teacher["token"]),
    )
    assert late_decision.status_code == 400


def test_qr_code_attendance(
    client: TestClient, approved_teacher: dict, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    start = class_start()
    cls = schedule_one(client, approved_teacher["token"], start, [asha["id"]])
    qr_url = f"{API}/attendance/classes/{cls['id']}/qr"

    set_now(monkeypatch, start - timedelta(minutes=30))
    assert client.get(qr_url, headers=auth(approved_teacher["token"])).status_code == 400

    set_now(monkeypatch, start + timedelta(minutes=12))
    qr = client.get(qr_url, headers=auth(approved_teacher["token"])).json()
    assert qr["data_uri"].startswith("data:image/svg+xml")
    assert "/student/attendance/scan/" in qr["url"]
    token = qr["url"].rsplit("/", 1)[1]

    scanned = client.post(
        f"{API}/attendance/scan", json={"token": token}, headers=auth(asha["token"])
    )
    assert scanned.status_code == 200 and scanned.json()["status"] == "late"
    assert (
        client.post(
            f"{API}/attendance/scan", json={"token": token}, headers=auth(ravi["token"])
        ).status_code
        == 403
    )
    tampered = client.post(
        f"{API}/attendance/scan", json={"token": token[:-4] + "abcd"}, headers=auth(asha["token"])
    )
    assert tampered.status_code == 400 and tampered.json()["error"]["code"] == "qr_invalid"

    # A login token is not a QR token.
    login = client.post(
        f"{API}/attendance/scan", json={"token": asha["token"]}, headers=auth(asha["token"])
    )
    assert login.status_code == 400


def test_import_attendance_from_meet_or_zoom(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    db.get(User, ravi["id"]).name = "Ravi Kumar"  # the factory names every student "Asha Roy"
    db.commit()
    monkeypatch.setattr(
        meetings,
        "create_meeting",
        lambda db, tid, platform, **kw: meetings.MeetingDetails(
            join_url=MEET_LINK, provider_ref="space-1"
        ),
    )
    start = class_start()
    auto = schedule_one(
        client,
        approved_teacher["token"],
        start,
        [asha["id"], ravi["id"]],
        meeting_url=None,
        auto_create_link=True,
    )
    manual = schedule_one(
        client, approved_teacher["token"], start + timedelta(hours=2), [asha["id"]]
    )

    participants = [
        # Matched by email (any case), on time.
        meetings.Participant(
            name="Asha",
            email="ASHA@example.com",
            joined_at=start + timedelta(minutes=1),
            minutes_attended=55,
        ),
        # Matched by name, 20 minutes late.
        meetings.Participant(
            name="ravi kumar",
            email=None,
            joined_at=start + timedelta(minutes=20),
            minutes_attended=30,
        ),
        meetings.Participant(
            name="Stranger", email="x@example.com", joined_at=start, minutes_attended=60
        ),
        # A join from another session of a shared link: outside this class, ignored.
        meetings.Participant(
            name="Asha",
            email="asha@example.com",
            joined_at=start - timedelta(days=7),
            minutes_attended=60,
        ),
    ]
    monkeypatch.setattr(meetings, "fetch_participants", lambda db, tid, platform, ref: participants)

    set_now(monkeypatch, start + timedelta(minutes=30))
    result = client.post(
        f"{API}/attendance/classes/{auto['id']}/import", headers=auth(approved_teacher["token"])
    ).json()
    assert result == {"matched": 2, "updated": 2, "unmatched": ["Stranger"]}
    sheet = client.get(
        f"{API}/attendance/classes/{auto['id']}", headers=auth(approved_teacher["token"])
    ).json()
    by_email = {e["email"]: e for e in sheet["entries"]}
    assert by_email["asha@example.com"]["status"] == "present"
    assert by_email["asha@example.com"]["source"] == "import"
    assert by_email["ravi@example.com"]["status"] == "late"

    no_report = client.post(
        f"{API}/attendance/classes/{manual['id']}/import", headers=auth(approved_teacher["token"])
    )
    assert (
        no_report.status_code == 400 and no_report.json()["error"]["code"] == "no_provider_report"
    )


def test_low_attendance_alerts_reach_student_and_parent_once(
    client: TestClient, approved_teacher: dict, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    user = db.get(User, asha["id"])
    user.parent_email = "parent@example.com"
    db.commit()
    start = class_start()
    for day in range(3):
        schedule_one(client, approved_teacher["token"], start + timedelta(days=day), [asha["id"]])

    later = start + timedelta(days=3)
    attendance_service.finalize_due_classes(db, later)
    assert attendance_service.send_low_attendance_alerts(db, later) == 1
    db.commit()
    assert attendance_service.send_low_attendance_alerts(db, later) == 0  # once a month

    alerts = db.scalars(
        select(Notification).where(Notification.title == "Attendance below minimum")
    ).all()
    assert len(alerts) == 1 and "0%" in alerts[0].message
    recipients = db.scalars(
        select(OutboundMessage.recipient).where(
            OutboundMessage.subject.like("Attendance below minimum%")
        )
    ).all()
    assert "parent@example.com" in recipients


def test_reports_and_exports(
    client: TestClient,
    approved_teacher: dict,
    admin_token: str,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    start = class_start()
    schedule_one(client, approved_teacher["token"], start, [asha["id"], ravi["id"]])
    after_class = start + timedelta(hours=2)
    attendance_service.finalize_due_classes(db, after_class)
    db.commit()
    set_now(monkeypatch, after_class)  # reports count classes that have ended

    teacher = auth(approved_teacher["token"])
    classes = client.get(f"{API}/attendance/teacher/classes", headers=teacher).json()
    assert classes["total"] == 1 and classes["items"][0]["summary"]["absent"] == 2
    students = client.get(f"{API}/attendance/teacher/students", headers=teacher).json()
    assert all(s["below_minimum"] for s in students)

    for kind in ("students", "classes"):
        export = client.get(
            f"{API}/attendance/teacher/export", params={"kind": kind}, headers=teacher
        )
        assert export.status_code == 200
        assert export.headers["content-type"].startswith("application/vnd.openxmlformats")

    overview = client.get(f"{API}/admin/attendance/overview", headers=auth(admin_token)).json()
    assert overview["totals"]["held"] == 2 and overview["teachers"][0]["classes_held"] == 1
    assert len(overview["students"]) == 2
    export = client.get(
        f"{API}/admin/attendance/export", params={"kind": "teachers"}, headers=auth(admin_token)
    )
    assert export.status_code == 200
    assert client.get(f"{API}/admin/attendance/overview", headers=teacher).status_code == 403
