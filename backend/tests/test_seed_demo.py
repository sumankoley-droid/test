import io
import sys
from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.notifications.models import Notification, OutboundMessage
from app.modules.notifications.service import notify, notify_parent
from app.modules.payments.models import FeeDue
from app.modules.payments.service import create_monthly_dues
from app.modules.reviews.models import Review
from app.modules.users.models import User
from app.scripts.demo_data import PENDING_TUTORS, STUDENTS, TUTORS
from app.scripts.seed_demo import DEMO_PASSWORD, LESSON_MODES, demo_email, main, remove, seed
from tests.factories import API, auth, book_and_accept, make_approved_teacher, register_student

NOW = datetime(2026, 12, 11, 6, 30)  # fixed, so the billing day has always come


def login(client: TestClient, name: str) -> str:
    body = {"email": demo_email(name), "password": DEMO_PASSWORD}
    response = client.post(f"{API}/auth/login", json=body)
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def upload_signature(client: TestClient, token: str) -> None:
    image = io.BytesIO()
    Image.new("RGB", (120, 40), "navy").save(image, format="PNG")
    files = {"file": ("signature.png", image.getvalue(), "image/png")}
    url = f"{API}/certificates/teacher-signature"
    assert client.put(url, files=files, headers=auth(token)).status_code == 200


def stored_files() -> list[Path]:
    return [p for p in Path(settings.upload_dir).rglob("*") if p.is_file()]


def test_seed_adds_searchable_tutors_with_ratings(client: TestClient, db: Session) -> None:
    counts = seed(db, now=NOW)
    assert counts is not None
    assert counts["tutors"] == len(TUTORS) and counts["pending"] == len(PENDING_TUTORS)

    listed = client.get(f"{API}/teachers", params={"page_size": 100}).json()
    assert listed["total"] == len(TUTORS)  # tutors awaiting verification stay out of search
    rated = [t for t in listed["items"] if t["rating_count"] > 0]
    assert rated and all(3 <= float(t["rating_avg"]) <= 5 for t in rated)
    assert counts["reviews"] == sum(t["rating_count"] for t in listed["items"])

    found = client.get(f"{API}/teachers", params={"city": "Kolkata", "subject": "Chemistry"})
    assert [t["name"] for t in found.json()["items"]] == ["Sourav Ghosh"]

    assert seed(db) is None  # running it twice adds nothing


def test_seeded_data_reads_like_a_live_site(client: TestClient, db: Session) -> None:
    counts = seed(db, now=NOW)
    assert counts is not None
    bookings = db.scalars(select(Booking)).all()
    reviews = db.scalars(select(Review)).all()
    by_status = {s: [b for b in bookings if b.status == s] for s in BookingStatus}
    assert len(by_status[BookingStatus.COMPLETED]) == counts["completed"] > counts["reviews"] > 0
    assert len(by_status[BookingStatus.ACCEPTED]) == counts["ongoing"] > 0
    assert len(by_status[BookingStatus.PENDING]) == counts["requests"] > 0

    # Ids follow dates, as they would if these people had used the site.
    for rows in (db.scalars(select(User)).all(), bookings, reviews):
        assert sorted(rows, key=lambda r: r.id) == sorted(rows, key=lambda r: r.created_at)

    assert all(b.mode in LESSON_MODES[b.teacher_profile.mode] for b in bookings)
    live = [(b.student_id, b.subject) for b in by_status[BookingStatus.ACCEPTED]]
    live += [(b.student_id, b.subject) for b in by_status[BookingStatus.PENDING]]
    assert len(live) == len(set(live))  # never two open bookings for one subject

    gender = {s.name: s.gender for s in STUDENTS}
    texts = [(r.student.name, r.comment) for r in reviews]
    texts += [(b.student.name, b.message) for b in bookings if b.message]
    for student, text in texts:
        assert "{" not in text and "}" not in text
        if "my son" in text.lower():
            assert gender[student] == "m", text
        if "my daughter" in text.lower():
            assert gender[student] == "f", text

    # The fee cycle bills the ongoing tuitions like any other accepted booking.
    assert create_monthly_dues(db, NOW) > 0
    db.commit()
    billed = {due.booking_id for due in db.scalars(select(FeeDue))}
    assert billed and billed <= {b.id for b in by_status[BookingStatus.ACCEPTED]}

    for name in ("Kavya Reddy", "Aarav Gupta"):  # a tutor's and a student's booking list
        mine = client.get(f"{API}/bookings", headers=auth(login(client, name)))
        assert mine.status_code == 200 and mine.json()["total"] > 0


def test_remove_deletes_demo_data_and_keeps_real_data(
    client: TestClient, db: Session, admin_token: str
) -> None:
    real_teacher = make_approved_teacher(client, admin_token, email="real.teacher@example.org")
    real_student = register_student(client, email="real.student@example.org")
    book_and_accept(client, real_student, real_teacher)
    upload_signature(client, real_teacher["token"])
    seed(db)
    upload_signature(client, login(client, "Ananya Sharma"))
    [real_file, demo_file] = sorted(stored_files(), key=lambda p: p.stat().st_mtime_ns)

    assert remove(db) == len(TUTORS) + len(PENDING_TUTORS) + len(STUDENTS)
    db.expire_all()
    emails = set(db.scalars(select(User.email)))
    assert not [e for e in emails if e.startswith("demo.")]
    assert {"real.teacher@example.org", "real.student@example.org", "admin@example.com"} <= emails
    assert db.scalars(select(Review)).all() == []
    assert len(db.scalars(select(Booking)).all()) == 1
    assert client.get(f"{API}/teachers").json()["total"] == 1
    assert stored_files() == [real_file] and not demo_file.exists()
    assert remove(db) == 0


def test_demo_accounts_get_no_email_or_text(client: TestClient, db: Session, monkeypatch) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(settings, "sms_provider", "console")
    seed(db, now=NOW)
    register_student(client, email="real.student@example.org")
    demo = db.scalar(select(User).where(User.email == demo_email("Aarav Gupta")))
    real = db.scalar(select(User).where(User.email == "real.student@example.org"))
    demo.parent_email, demo.parent_phone = "parent@example.org", "9876501234"
    for user in (demo, real):
        notify(db, user.id, "Fee due", "Your December fee is due.", sms=True)
    notify_parent(db, demo, "Attendance below minimum", "Attendance is 60%.", sms=True)
    db.commit()

    sent_to = {m.recipient for m in db.scalars(select(OutboundMessage))}
    assert {real.email, real.phone} <= sent_to  # real accounts still get email and SMS
    assert not sent_to & {demo.email, demo.phone, "parent@example.org", "9876501234"}
    in_app = db.scalars(select(Notification).where(Notification.user_id == demo.id)).all()
    assert [n.title for n in in_app] == ["Fee due"]  # demo accounts still see it in the app


def test_command_line(session_factory, monkeypatch, capsys) -> None:
    monkeypatch.setattr("app.scripts.seed_demo.SessionLocal", session_factory)

    def run(*args: str) -> tuple[int, str]:
        monkeypatch.setattr(sys, "argv", ["seed_demo", *args])
        code = main()
        return code, capsys.readouterr().out

    code, out = run()
    assert code == 0 and "Added 25 verified demo tutors" in out
    assert "demo.ananya.sharma@example.com (tutor)" in out
    assert "demo.aarav.gupta@example.com (student)" in out
    assert run() == (0, "Demo data is already there. Run with --remove first to start again.\n")
    assert run("--remove") == (0, "Removed 46 demo accounts and everything linked to them.\n")

    monkeypatch.setattr(settings, "environment", "production")
    assert run()[0] == 1
