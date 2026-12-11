"""The monthly fee cycle (Section 16.5) and the overdue rule (16.9), driven with fixed dates."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import local_today
from app.jobs.registry import load_jobs
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.bookings.models import Booking
from app.modules.classes.models import ClassPlatform, LiveClass
from app.modules.payments import service
from app.modules.payments.access import is_blocked_for_overdue
from app.modules.payments.models import FeeDue
from tests.factories import API, auth, make_approved_teacher, register_student, student_id
from tests.payments_helpers import (
    accept_with_plan,
    one_time_due,
    pay_with_fake_gateway,
    set_fees,
    set_platform_settings,
)


def _set_booking(db: Session, booking_id: int, **values) -> None:  # noqa: ANN003
    booking = db.get(Booking, booking_id)
    for key, value in values.items():
        setattr(booking, key, value)
    db.commit()


def _dues(db: Session, booking_id: int) -> list[FeeDue]:
    db.expire_all()
    return list(
        db.scalars(select(FeeDue).where(FeeDue.booking_id == booking_id).order_by(FeeDue.period))
    )


def test_monthly_dues_are_created_once_per_month(
    client: TestClient, approved_teacher: dict, db: Session
) -> None:
    student = register_student(client)
    booking = accept_with_plan(client, student, approved_teacher, "monthly")
    _set_booking(
        db, booking["id"], start_date=date(2026, 3, 10), responded_at=datetime(2026, 3, 1, 5, 0)
    )

    assert service.create_monthly_dues(db, datetime(2026, 3, 15, 6, 0)) == 1
    db.commit()
    assert service.create_monthly_dues(db, datetime(2026, 3, 15, 7, 0)) == 0  # idempotent
    db.commit()
    dues = _dues(db, booking["id"])
    assert [(d.period, d.amount, d.due_date) for d in dues] == [
        ("2026-03", Decimal("2500.00"), date(2026, 3, 22))  # due 7 days after creation
    ]
    assert dues[0].description == "Maths tuition, March 2026"

    service.create_monthly_dues(db, datetime(2026, 4, 2, 6, 0))
    db.commit()
    assert [d.period for d in _dues(db, booking["id"])] == ["2026-03", "2026-04"]

    titles = [
        n["title"]
        for n in client.get(f"{API}/notifications", headers=auth(student)).json()["items"]
    ]
    assert titles.count("New fee due") == 2


def test_no_due_before_the_billing_day_or_the_start(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_platform_settings(client, admin_token, **{"fees.due_day": 5})
    student = register_student(client)
    booking = accept_with_plan(client, student, approved_teacher, "monthly")
    _set_booking(
        db, booking["id"], start_date=date(2026, 5, 20), responded_at=datetime(2026, 3, 1, 5, 0)
    )
    # 3 April: before the billing day (5th), and tuition only starts in May.
    assert service.create_monthly_dues(db, datetime(2026, 4, 3, 6, 0)) == 0
    assert service.create_monthly_dues(db, datetime(2026, 4, 6, 6, 0)) == 0
    assert service.create_monthly_dues(db, datetime(2026, 5, 6, 6, 0)) == 1
    db.commit()
    assert [d.period for d in _dues(db, booking["id"])] == ["2026-05"]


def test_first_month_pro_rata(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_platform_settings(client, admin_token, **{"fees.prorate_first_month": True})
    student = register_student(client)
    booking = accept_with_plan(client, student, approved_teacher, "monthly")
    _set_booking(
        db, booking["id"], start_date=date(2026, 3, 17), responded_at=datetime(2026, 3, 1, 5, 0)
    )
    service.create_monthly_dues(db, datetime(2026, 3, 18, 6, 0))
    service.create_monthly_dues(db, datetime(2026, 4, 1, 6, 0))
    db.commit()
    dues = _dues(db, booking["id"])
    # 15 of March's 31 days: 2500 * 15 / 31 = 1209.68. April is a full month.
    assert [(d.period, d.amount) for d in dues] == [
        ("2026-03", Decimal("1209.68")),
        ("2026-04", Decimal("2500.00")),
    ]
    assert "pro-rata" in dues[0].description


def test_per_class_dues_bill_attended_classes(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_fees(client, approved_teacher, per_class_fee="300.00")
    student = register_student(client)
    booking = accept_with_plan(client, student, approved_teacher, "per_class")
    _set_booking(db, booking["id"], responded_at=datetime(2026, 2, 20, 5, 0))
    other_teacher = make_approved_teacher(client, admin_token)
    sid = student_id(client, student)

    def lesson(teacher_id: int, when: datetime, status: AttendanceStatus | None) -> None:
        live = LiveClass(
            teacher_profile_id=teacher_id,
            title="Algebra",
            subject="Maths",
            starts_at=when,
            ends_at=when + timedelta(minutes=60),
            duration_minutes=60,
            platform=ClassPlatform.GOOGLE_MEET,
            meeting_url="https://meet.google.com/abc-defg-hij",
        )
        db.add(live)
        db.flush()
        if status is not None:
            db.add(AttendanceRecord(class_id=live.id, student_id=sid, status=status))

    lesson(approved_teacher["id"], datetime(2026, 3, 2, 11, 30), AttendanceStatus.PRESENT)
    lesson(approved_teacher["id"], datetime(2026, 3, 9, 11, 30), AttendanceStatus.LATE)
    lesson(approved_teacher["id"], datetime(2026, 3, 16, 11, 30), AttendanceStatus.ABSENT)
    lesson(approved_teacher["id"], datetime(2026, 3, 23, 11, 30), AttendanceStatus.EXCUSED)
    lesson(approved_teacher["id"], datetime(2026, 4, 6, 11, 30), AttendanceStatus.PRESENT)  # April
    lesson(
        other_teacher["id"], datetime(2026, 3, 3, 11, 30), AttendanceStatus.PRESENT
    )  # not theirs
    db.commit()

    service.create_monthly_dues(db, datetime(2026, 4, 2, 6, 0))
    db.commit()
    dues = _dues(db, booking["id"])
    assert [(d.period, d.classes_count, d.amount) for d in dues] == [
        ("2026-03", 2, Decimal("600.00"))
    ]
    assert dues[0].description == "Maths tuition, 2 classes in March 2026"


def test_reminders_overdue_and_late_fee(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_platform_settings(client, admin_token, **{"fees.late_fee": 200, "fees.grace_days": 5})
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due_id = one_time_due(client, student, approved_teacher)["id"]
    due = db.get(FeeDue, due_id)
    due.due_date = date(2026, 5, 10)
    due.created_at = datetime(2026, 5, 1, 6, 0)
    db.commit()

    def run(day: int) -> None:
        service.process_due_reminders(db, datetime(2026, 5, day, 6, 0))
        db.commit()

    def titles() -> list[str]:
        items = client.get(f"{API}/notifications?page_size=50", headers=auth(student)).json()[
            "items"
        ]
        return [n["title"] for n in items]

    run(5)  # too early (the reminder goes 3 days before)
    assert "Fee due soon" not in titles()
    run(8)
    run(9)
    assert titles().count("Fee due soon") == 1
    run(10)
    assert titles().count("Fee due today") == 1
    run(11)
    db.expire_all()
    assert db.get(FeeDue, due_id).status == "overdue"
    assert titles().count("Fee overdue") == 1
    run(15)  # inside the 5-day grace period
    db.expire_all()
    assert db.get(FeeDue, due_id).late_fee == Decimal("0.00")
    run(16)
    run(17)
    db.expire_all()
    late = db.get(FeeDue, due_id)
    assert late.late_fee == Decimal("200.00") and late.total == Decimal("5200.00")
    assert titles().count("Late fee added") == 1

    # The late fee is part of what the student pays.
    order = client.post(f"{API}/fees/dues/{due_id}/pay", headers=auth(student)).json()
    assert order["amount_paise"] == 520000


def test_overdue_fees_can_block_classes_and_tests(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due_id = one_time_due(client, student, approved_teacher)["id"]
    sid = student_id(client, student)
    due = db.get(FeeDue, due_id)
    due.due_date = local_today() - timedelta(days=10)
    db.commit()

    assert is_blocked_for_overdue(db, sid) is False  # off by default
    set_platform_settings(client, admin_token, **{"fees.block_after_overdue_days": 15})
    assert is_blocked_for_overdue(db, sid) is False  # only 10 days late
    set_platform_settings(client, admin_token, **{"fees.block_after_overdue_days": 7})
    assert is_blocked_for_overdue(db, sid) is True

    pay_with_fake_gateway(client, student, due_id)
    db.expire_all()
    assert is_blocked_for_overdue(db, sid) is False


def test_fee_jobs_are_registered(client: TestClient) -> None:
    jobs = load_jobs()
    assert {"fee-dues", "fee-reminders"} <= set(jobs)
