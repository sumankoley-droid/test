"""Online classes (Section 14) and the Section 12 checklist for them."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service as attendance_service
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.classes import service as classes_service
from app.modules.classes.models import ClassStatus, LiveClass
from app.modules.integrations import meetings
from app.modules.notifications.models import Notification
from tests.classes_helpers import (
    MEET_LINK,
    ZOOM_LINK,
    add_students,
    class_start,
    iso,
    parse_iso,
    schedule,
    schedule_one,
    set_now,
)
from tests.factories import API, auth, complete_teacher_profile, register_student, register_teacher


def test_links_are_checked_and_only_meet_or_zoom_allowed(
    client: TestClient, approved_teacher: dict
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    start = class_start()
    bad_links = [
        ("google_meet", "https://evil.example.com/abc-defg-hij"),
        ("google_meet", "http://meet.google.com/abc-defg-hij"),
        ("google_meet", "https://meet.google.com.evil.com/abc-defg-hij"),
        ("google_meet", "https://user@meet.google.com/abc-defg-hij"),
        ("zoom", MEET_LINK),
        ("zoom", "https://zoom.us.evil.com/j/123"),
    ]
    for platform, link in bad_links:
        response = schedule(
            client,
            approved_teacher["token"],
            start,
            [asha["id"]],
            platform=platform,
            meeting_url=link,
        )
        assert response.status_code == 400, (platform, link)
        assert response.json()["error"]["code"] == "invalid_meeting_link"

    zoom = schedule(
        client,
        approved_teacher["token"],
        start,
        [asha["id"]],
        platform="zoom",
        meeting_url=ZOOM_LINK,
    )
    assert zoom.status_code == 201
    missing = schedule(
        client,
        approved_teacher["token"],
        start + timedelta(hours=3),
        [asha["id"]],
        meeting_url=None,
    )
    assert missing.json()["error"]["code"] == "meeting_link_required"


def test_overlaps_past_times_and_eligibility(
    client: TestClient, approved_teacher: dict, admin_token: str
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    token = approved_teacher["token"]
    start = class_start()
    schedule_one(client, token, start, [asha["id"]])

    overlap = schedule(client, token, start + timedelta(minutes=30), [asha["id"]])
    assert overlap.status_code == 409 and overlap.json()["error"]["code"] == "class_overlap"
    back_to_back = schedule(client, token, start + timedelta(minutes=60), [asha["id"]])
    assert back_to_back.status_code == 201

    past = schedule(client, token, start - timedelta(hours=3), [asha["id"]])
    assert past.status_code == 400

    # A pending booking does not make someone the teacher's student.
    stranger = register_student(client, email="stranger@example.com")
    stranger_id = client.get(f"{API}/users/me", headers=auth(stranger)).json()["id"]
    not_mine = schedule(client, token, start + timedelta(hours=5), [stranger_id])
    assert not_mine.status_code == 400

    pending_teacher = register_teacher(client, email="new@example.com")
    complete_teacher_profile(client, pending_teacher)
    response = schedule(client, pending_teacher, start, [asha["id"]])
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "teacher_not_approved"


def test_only_invited_students_see_the_class_and_never_the_link(
    client: TestClient, approved_teacher: dict, db: Session
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    cls = schedule_one(client, approved_teacher["token"], class_start(), [asha["id"]])

    invited = client.get(f"{API}/classes/{cls['id']}", headers=auth(asha["token"]))
    assert invited.status_code == 200
    assert invited.json()["meeting_url"] is None and invited.json()["invitees"] == []
    assert client.get(f"{API}/classes/{cls['id']}", headers=auth(ravi["token"])).status_code == 404
    assert client.get(f"{API}/classes", headers=auth(ravi["token"])).json()["total"] == 0
    assert client.get(f"{API}/classes", headers=auth(asha["token"])).json()["total"] == 1

    teacher_view = client.get(
        f"{API}/classes/{cls['id']}", headers=auth(approved_teacher["token"])
    ).json()
    assert teacher_view["meeting_url"] == MEET_LINK
    assert [i["email"] for i in teacher_view["invitees"]] == ["asha@example.com"]

    titles = db.scalars(select(Notification.title).where(Notification.user_id == asha["id"])).all()
    assert "Class scheduled" in titles


def test_join_opens_shortly_before_class_and_marks_present_or_late(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    start = class_start()
    cls = schedule_one(client, approved_teacher["token"], start, [asha["id"], ravi["id"]])
    join = f"{API}/classes/{cls['id']}/join"

    set_now(monkeypatch, start - timedelta(minutes=15))
    early = client.post(join, headers=auth(asha["token"]))
    assert early.status_code == 400 and early.json()["error"]["code"] == "join_not_open"
    listed = client.get(f"{API}/classes", headers=auth(asha["token"])).json()["items"][0]
    assert listed["can_join"] is False

    set_now(monkeypatch, start - timedelta(minutes=5))
    listed = client.get(f"{API}/classes", headers=auth(asha["token"])).json()["items"][0]
    assert listed["can_join"] is True
    on_time = client.post(join, headers=auth(asha["token"]))
    assert on_time.status_code == 200
    assert on_time.json()["meeting_url"] == MEET_LINK
    assert on_time.json()["attendance_status"] == "present"

    set_now(monkeypatch, start + timedelta(minutes=15))
    late = client.post(join, headers=auth(ravi["token"]))
    assert late.json()["attendance_status"] == "late"
    again = client.post(join, headers=auth(asha["token"]))  # rejoining keeps the first arrival
    assert again.json()["attendance_status"] == "present"

    set_now(monkeypatch, start + timedelta(minutes=61))
    assert client.post(join, headers=auth(asha["token"])).json()["error"]["code"] == "class_ended"

    sheet = client.get(
        f"{API}/attendance/classes/{cls['id']}", headers=auth(approved_teacher["token"])
    ).json()
    by_email = {e["email"]: e for e in sheet["entries"]}
    assert by_email["asha@example.com"]["status"] == "present"
    assert by_email["asha@example.com"]["source"] == "join"
    assert by_email["ravi@example.com"]["status"] == "late"


def test_overdue_fees_block_joining(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    start = class_start()
    cls = schedule_one(client, approved_teacher["token"], start, [asha["id"]])
    monkeypatch.setattr("app.modules.payments.access.is_blocked_for_overdue", lambda db, sid: True)
    set_now(monkeypatch, start)
    response = client.post(f"{API}/classes/{cls['id']}/join", headers=auth(asha["token"]))
    assert response.status_code == 403 and response.json()["error"]["code"] == "fees_overdue"


def test_recurring_series_and_cancelling_the_rest(
    client: TestClient, approved_teacher: dict, db: Session
) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    start = class_start(hours_ahead=3)
    local_start = classes_service.to_local(start)
    until = (local_start + timedelta(days=4)).date().isoformat()
    response = schedule(
        client,
        approved_teacher["token"],
        start,
        [],
        audience={"all_students": True},
        repeat={"weekdays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"], "until": until},
    )
    assert response.status_code == 201, response.text
    series = response.json()
    assert len(series) == 5
    assert len({c["series_id"] for c in series}) == 1 and series[0]["series_id"]
    assert series[0]["invitee_count"] == 2
    local_times = {
        classes_service.to_local(parse_iso(c["starts_at"])).strftime("%H:%M") for c in series
    }
    assert local_times == {local_start.strftime("%H:%M")}

    # The series blocks overlapping one-off classes on its days.
    clash = schedule(client, approved_teacher["token"], start + timedelta(days=2), [asha["id"]])
    assert clash.status_code == 409

    second = series[1]["id"]
    cancelled = client.post(
        f"{API}/classes/{second}/cancel",
        json={"reason": "Teacher travelling", "whole_series": True},
        headers=auth(approved_teacher["token"]),
    )
    assert cancelled.status_code == 200
    statuses = [db.get(LiveClass, c["id"]).status for c in series]
    assert statuses == [ClassStatus.SCHEDULED] + [ClassStatus.CANCELLED] * 4
    messages = db.scalars(
        select(Notification.message).where(
            Notification.user_id == asha["id"], Notification.title == "Class cancelled"
        )
    ).all()
    assert len(messages) == 1 and messages[0].startswith("4 classes")


def test_reschedule_edit_rules_and_recordings(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    token = approved_teacher["token"]
    start = class_start()
    first = schedule_one(client, token, start, [asha["id"]])
    second = schedule_one(client, token, start + timedelta(hours=2), [asha["id"]])

    clash = client.post(
        f"{API}/classes/{second['id']}/reschedule",
        json={"starts_at": iso(start + timedelta(minutes=30))},
        headers=auth(token),
    )
    assert clash.status_code == 409
    moved = client.post(
        f"{API}/classes/{second['id']}/reschedule",
        json={"starts_at": iso(start + timedelta(hours=4)), "duration_minutes": 90},
        headers=auth(token),
    ).json()
    assert moved["duration_minutes"] == 90 and moved["rescheduled_at"] is not None
    titles = db.scalars(select(Notification.title).where(Notification.user_id == asha["id"])).all()
    assert "Class rescheduled" in titles

    edit = {
        "title": "Algebra II",
        "subject": "Maths",
        "platform": "zoom",
        "meeting_url": ZOOM_LINK,
        "meeting_id": "123 456 7890",
        "passcode": "abc123",
        "notes": "Bring the workbook",
    }
    edited = client.put(f"{API}/classes/{first['id']}", json=edit, headers=auth(token)).json()
    assert edited["title"] == "Algebra II" and edited["meeting_url"] == ZOOM_LINK

    early_recording = client.put(
        f"{API}/classes/{first['id']}/recording",
        json={"recording_url": "https://drive.google.com/file/d/abc/view"},
        headers=auth(token),
    )
    assert early_recording.status_code == 400

    set_now(monkeypatch, start + timedelta(hours=3))  # the first class is over
    assert (
        client.put(f"{API}/classes/{first['id']}", json=edit, headers=auth(token)).status_code
        == 400
    )
    assert (
        client.post(
            f"{API}/classes/{first['id']}/cancel", json={"reason": "Too late"}, headers=auth(token)
        ).status_code
        == 400
    )
    bad = client.put(
        f"{API}/classes/{first['id']}/recording",
        json={"recording_url": "https://evil.example.com/video"},
        headers=auth(token),
    )
    assert bad.status_code == 400
    recording = client.put(
        f"{API}/classes/{first['id']}/recording",
        json={"recording_url": "https://drive.google.com/file/d/abc/view"},
        headers=auth(token),
    ).json()
    assert recording["recording_url"].startswith("https://drive.google.com/")
    student_view = client.get(f"{API}/classes/{first['id']}", headers=auth(asha["token"])).json()
    assert student_view["recording_url"] == recording["recording_url"]
    assert student_view["status"] == "completed"


def test_study_material_is_private_to_the_class(client: TestClient, approved_teacher: dict) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    token = approved_teacher["token"]
    cls = schedule_one(client, token, class_start(), [asha["id"]])

    link = client.post(
        f"{API}/classes/{cls['id']}/materials/link",
        json={"title": "Worksheet", "url": "https://docs.google.com/document/d/abc"},
        headers=auth(token),
    )
    assert link.status_code == 201
    pdf = b"%PDF-1.4 homework"
    upload = client.post(
        f"{API}/classes/{cls['id']}/materials/file",
        data={"title": "Homework"},
        files={"file": ("homework.pdf", pdf, "application/pdf")},
        headers=auth(token),
    )
    assert upload.status_code == 201, upload.text
    file_url = f"{API}/classes/{cls['id']}/materials/{upload.json()['id']}/file"
    assert client.get(file_url, headers=auth(asha["token"])).content == pdf
    assert client.get(file_url, headers=auth(ravi["token"])).status_code == 404

    detail = client.get(f"{API}/classes/{cls['id']}", headers=auth(asha["token"])).json()
    assert [m["title"] for m in detail["materials"]] == ["Worksheet", "Homework"]
    deleted = client.delete(
        f"{API}/classes/{cls['id']}/materials/{link.json()['id']}", headers=auth(token)
    )
    assert deleted.status_code == 204


def test_invitees_can_be_changed_before_class(client: TestClient, approved_teacher: dict) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    token = approved_teacher["token"]
    batch = client.post(
        f"{API}/batches", json={"name": "Evening", "student_ids": [ravi["id"]]}, headers=auth(token)
    ).json()
    cls = schedule_one(client, token, class_start(), [asha["id"]])
    updated = client.put(
        f"{API}/classes/{cls['id']}/invitees",
        json={"student_ids": [], "batch_ids": [batch["id"]]},
        headers=auth(token),
    ).json()
    assert [i["email"] for i in updated["invitees"]] == ["ravi@example.com"]
    assert client.get(f"{API}/classes/{cls['id']}", headers=auth(asha["token"])).status_code == 404


def test_automatic_links_use_the_meeting_integration(
    client: TestClient, approved_teacher: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    monkeypatch.setattr(
        meetings,
        "create_meeting",
        lambda *a, **kw: (_ for _ in ()).throw(meetings.MeetingIntegrationError("Not set up")),
    )
    not_set_up = schedule(
        client,
        approved_teacher["token"],
        class_start(),
        [asha["id"]],
        meeting_url=None,
        auto_create_link=True,
    )
    assert not_set_up.status_code == 400
    assert not_set_up.json()["error"]["code"] == "meeting_integration"

    calls = []

    def fake_create(db, teacher_profile_id, platform, *, title, starts_at, duration_minutes):  # noqa: ANN001, ANN202
        calls.append(starts_at)
        return meetings.MeetingDetails(
            join_url=MEET_LINK, meeting_id="abc-defg-hij", provider_ref=f"event-{len(calls)}"
        )

    monkeypatch.setattr(meetings, "create_meeting", fake_create)
    start = class_start()
    until = (classes_service.to_local(start) + timedelta(days=2)).date().isoformat()
    created = schedule(
        client,
        approved_teacher["token"],
        start,
        [asha["id"]],
        meeting_url=None,
        auto_create_link=True,
        repeat={
            "weekdays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "until": until,
            "link_per_class": True,
        },
    )
    assert created.status_code == 201, created.text
    assert len(calls) == 3
    detail = client.get(
        f"{API}/classes/{created.json()[0]['id']}", headers=auth(approved_teacher["token"])
    ).json()
    assert detail["link_auto_created"] is True and detail["meeting_url"] == MEET_LINK


def test_reminders_and_status_jobs(client: TestClient, approved_teacher: dict, db: Session) -> None:
    asha, ravi = add_students(client, approved_teacher, "asha@example.com", "ravi@example.com")
    start = class_start()
    cls = schedule_one(client, approved_teacher["token"], start, [asha["id"], ravi["id"]])

    assert classes_service.send_due_reminders(db, start - timedelta(minutes=59)) == 1
    assert classes_service.send_due_reminders(db, start - timedelta(minutes=58)) == 0
    assert classes_service.send_due_reminders(db, start - timedelta(minutes=9)) == 1
    db.commit()
    titles = db.scalars(select(Notification.title).where(Notification.user_id == asha["id"])).all()
    assert "Class starts in about 1 hour" in titles and "Class starts in 9 minutes" in titles

    assert classes_service.mark_live(db, start + timedelta(minutes=1)) == 1
    db.commit()
    db.expire_all()
    assert db.get(LiveClass, cls["id"]).status == ClassStatus.LIVE

    assert attendance_service.finalize_due_classes(db, start + timedelta(minutes=61)) == 1
    db.commit()
    db.expire_all()
    assert db.get(LiveClass, cls["id"]).status == ClassStatus.COMPLETED
    records = db.scalars(
        select(AttendanceRecord).where(AttendanceRecord.class_id == cls["id"])
    ).all()
    assert {r.status for r in records} == {AttendanceStatus.ABSENT} and len(records) == 2
    assert attendance_service.finalize_due_classes(db, start + timedelta(minutes=62)) == 0


def test_lists_calendar_and_admin_view(
    client: TestClient, approved_teacher: dict, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    (asha,) = add_students(client, approved_teacher, "asha@example.com")
    token = approved_teacher["token"]
    start = class_start()
    cls = schedule_one(client, token, start, [asha["id"]])
    local_day = classes_service.to_local(start).date().isoformat()

    calendar = client.get(
        f"{API}/classes/calendar",
        params={"start": local_day, "end": local_day},
        headers=auth(asha["token"]),
    ).json()
    assert [c["id"] for c in calendar] == [cls["id"]]
    too_long = client.get(
        f"{API}/classes/calendar",
        params={"start": "2026-01-01", "end": "2026-06-01"},
        headers=auth(token),
    )
    assert too_long.status_code == 400

    admin = client.get(
        f"{API}/admin/classes", params={"status": "scheduled"}, headers=auth(admin_token)
    ).json()
    assert admin["total"] == 1 and admin["items"][0]["teacher_name"] == "Ravi Sen"
    assert client.get(f"{API}/admin/classes", headers=auth(token)).status_code == 403

    set_now(monkeypatch, start + timedelta(hours=2))
    assert (
        client.get(f"{API}/classes", params={"view": "past"}, headers=auth(asha["token"])).json()[
            "total"
        ]
        == 1
    )
    assert client.get(f"{API}/classes", headers=auth(asha["token"])).json()["total"] == 0
    completed = client.get(
        f"{API}/admin/classes", params={"status": "completed"}, headers=auth(admin_token)
    ).json()
    assert completed["total"] == 1
