"""Certificates (Section 15) and the Section 12 certificate checklist."""

import io
import re
from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.bookings.models import Booking
from app.modules.certificates import hooks
from app.modules.certificates import pdf as certificate_pdf
from app.modules.certificates.models import Certificate, CertificateType
from app.modules.classes.models import ClassPlatform, ClassStatus, LiveClass
from app.modules.exams.models import AttemptStatus, Exam, ExamAttempt
from tests.factories import (
    API,
    PASSWORD,
    auth,
    book_and_accept,
    register_student,
    student_id,
)

NUMBER = re.compile(r"^TH-\d{4}-\d{6}$")
TEMPLATES = f"{API}/admin/certificate-templates"


def png_bytes(color: str = "navy") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 40), color).save(buffer, format="PNG")
    return buffer.getvalue()


def jpeg_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 40), "black").save(buffer, format="JPEG")
    return buffer.getvalue()


def complete(client: TestClient, teacher: dict, booking_id: int) -> None:
    response = client.post(f"{API}/bookings/{booking_id}/complete", headers=auth(teacher["token"]))
    assert response.status_code == 200, response.text


def my_certificates(client: TestClient, token: str) -> list[dict]:
    return client.get(f"{API}/certificates/mine", headers=auth(token)).json()["items"]


def test_completing_a_tuition_issues_one_certificate(
    client: TestClient, approved_teacher: dict, db: Session
) -> None:
    student = register_student(client)
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])

    [cert] = my_certificates(client, student)
    assert cert["type"] == "course_completion"
    assert NUMBER.match(cert["number"])
    assert cert["title"] == "Maths tuition (Class 10 CBSE)"
    assert cert["teacher_name"] == "Ravi Sen"
    assert cert["period_start"] == booking["start_date"]

    client.cookies.clear()  # verification needs no login, and the number is not case-sensitive
    check = client.get(f"{API}/certificates/verify/{cert['number'].lower()}")
    assert check.status_code == 200
    assert check.json()["valid"] is True
    assert check.json()["student_name"] == "Asha Roy"
    assert "email" not in check.json()

    pdf = client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(student))
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    notes = client.get(f"{API}/notifications", headers=auth(student)).json()["items"]
    assert any(n["title"] == "Certificate issued" for n in notes)

    # Running the hook again issues nothing new.
    hooks.on_booking_completed(db, db.get(Booking, booking["id"]))
    db.commit()
    assert len(db.scalars(select(Certificate)).all()) == 1


def test_certificate_numbers_are_unique(client: TestClient, approved_teacher: dict) -> None:
    numbers = set()
    for i in range(3):
        student = register_student(client, email=f"s{i}@example.com")
        booking = book_and_accept(client, student, approved_teacher)
        complete(client, approved_teacher, booking["id"])
        numbers |= {c["number"] for c in my_certificates(client, student)}
    assert len(numbers) == 3 and all(NUMBER.match(n) for n in numbers)


def test_qr_code_opens_the_verification_page(
    client: TestClient, approved_teacher: dict, monkeypatch
) -> None:
    encoded: list[str] = []
    real = certificate_pdf.qr_drawing

    def spy(data: str, size_mm: float = 30):  # noqa: ANN202
        encoded.append(data)
        return real(data, size_mm)

    monkeypatch.setattr(certificate_pdf, "qr_drawing", spy)
    student = register_student(client)
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])
    [cert] = my_certificates(client, student)
    client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(student))

    expected = f"{settings.public_app_url}/verify-certificate/{cert['number']}"
    assert encoded == [expected]
    assert cert["verify_url"] == expected


def test_attendance_condition_for_completion_certificate(
    client: TestClient, admin_token: str, approved_teacher: dict, db: Session
) -> None:
    client.put(
        f"{API}/admin/settings",
        json={"values": {"certificates.completion_min_attendance_percent": 75}},
        headers=auth(admin_token),
    )
    low = register_student(client, email="low@example.com")
    no_classes = register_student(client, email="none@example.com")
    low_booking = book_and_accept(client, low, approved_teacher)
    no_classes_booking = book_and_accept(client, no_classes, approved_teacher)
    low_id = student_id(client, low)  # before writing: API calls share the test connection
    for booking in (low_booking, no_classes_booking):  # accepted a month ago
        db.get(Booking, booking["id"]).responded_at = utcnow() - timedelta(days=30)
    statuses = [
        AttendanceStatus.PRESENT,
        AttendanceStatus.ABSENT,
        AttendanceStatus.ABSENT,
        AttendanceStatus.ABSENT,
        AttendanceStatus.EXCUSED,  # does not count either way
    ]
    for day, status in enumerate(statuses):
        starts_at = utcnow() - timedelta(days=20 - day)
        live = LiveClass(
            teacher_profile_id=approved_teacher["id"],
            title=f"Class {day}",
            subject="Maths",
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=60),
            duration_minutes=60,
            platform=ClassPlatform.ZOOM,
            meeting_url="https://zoom.us/j/123456789",
            status=ClassStatus.COMPLETED,
        )
        db.add(live)
        db.flush()
        db.add(AttendanceRecord(class_id=live.id, student_id=low_id, status=status))
    db.commit()

    complete(client, approved_teacher, low_booking["id"])  # 1 of 4 classes = 25%
    complete(client, approved_teacher, no_classes_booking["id"])  # no classes: no condition
    assert my_certificates(client, low) == []
    assert len(my_certificates(client, no_classes)) == 1


def _exam_with_attempts(db: Session, teacher_id: int, scores: dict[int, list[Decimal]]) -> Exam:
    now = utcnow()
    exam = Exam(
        teacher_profile_id=teacher_id,
        title="Algebra unit test",
        subject="Maths",
        duration_minutes=30,
        starts_at=now - timedelta(days=2),
        ends_at=now - timedelta(days=1),
        total_marks=Decimal("50"),
        pass_marks=Decimal("20"),
    )
    db.add(exam)
    db.flush()
    minute = 0
    for student, attempt_scores in scores.items():
        for number, score in enumerate(attempt_scores, start=1):
            minute += 1
            db.add(
                ExamAttempt(
                    exam_id=exam.id,
                    student_id=student,
                    attempt_number=number,
                    started_at=now - timedelta(days=2),
                    deadline_at=now - timedelta(days=2) + timedelta(minutes=30),
                    submitted_at=now - timedelta(days=2) + timedelta(minutes=minute),
                    status=AttemptStatus.EVALUATED,
                    score=score,
                )
            )
    db.commit()
    return exam


def test_exam_results_issue_achievement_and_merit(
    client: TestClient, approved_teacher: dict, db: Session
) -> None:
    ids = [
        student_id(client, register_student(client, email=f"s{i}@example.com")) for i in range(5)
    ]
    exam = _exam_with_attempts(
        db,
        approved_teacher["id"],
        {
            ids[0]: [Decimal("45")],  # submits first
            ids[1]: [Decimal("45")],  # same score, later: ranks second
            ids[2]: [Decimal("30")],
            ids[3]: [Decimal("5"), Decimal("25")],  # the best attempt counts
            ids[4]: [Decimal("10")],  # below the pass mark of 20
        },
    )
    hooks.on_exam_results_published(db, exam)
    db.commit()
    hooks.on_exam_results_published(db, exam)  # nothing is issued twice
    db.commit()

    certs = db.scalars(select(Certificate).where(Certificate.exam_id == exam.id)).all()
    passed = {c.student_id for c in certs if c.type == CertificateType.TEST_ACHIEVEMENT}
    merit = {c.student_id: c.rank for c in certs if c.type == CertificateType.MERIT}
    assert passed == set(ids[:4])
    assert merit == {ids[0]: 1, ids[1]: 2, ids[2]: 3}
    top = next(c for c in certs if c.student_id == ids[0] and c.type == CertificateType.MERIT)
    assert (top.score_text, top.grade, top.title) == ("45 / 50 (90%)", "A+", "Algebra unit test")


def test_achievement_threshold_setting(
    client: TestClient, admin_token: str, approved_teacher: dict, db: Session
) -> None:
    client.put(
        f"{API}/admin/settings",
        json={"values": {"certificates.achievement_min_percent": 70}},
        headers=auth(admin_token),
    )
    ids = [
        student_id(client, register_student(client, email=f"s{i}@example.com")) for i in range(2)
    ]
    exam = _exam_with_attempts(
        db, approved_teacher["id"], {ids[0]: [Decimal("40")], ids[1]: [Decimal("30")]}
    )  # 80% and 60%: both pass the pass mark, only one reaches 70%
    hooks.on_exam_results_published(db, exam)
    db.commit()
    holders = {c.student_id for c in db.scalars(select(Certificate))}
    assert holders == {ids[0]}


def test_manual_issue_rules(client: TestClient, admin_token: str, approved_teacher: dict) -> None:
    student = register_student(client)
    outsider = register_student(client, email="outsider@example.com")
    booking = book_and_accept(client, student, approved_teacher)
    teacher = auth(approved_teacher["token"])
    sid, outsider_id = student_id(client, student), student_id(client, outsider)
    url = f"{API}/certificates"

    workshop = {"student_id": sid, "type": "participation", "title": "Science workshop"}
    assert client.post(url, json=workshop, headers=teacher).status_code == 201
    assert client.post(url, json=workshop, headers=teacher).status_code == 409
    not_mine = client.post(url, json={**workshop, "student_id": outsider_id}, headers=teacher)
    assert not_mine.status_code == 400
    assert client.post(url, json=workshop, headers=auth(student)).status_code == 403
    by_admin = client.post(
        url, json={**workshop, "student_id": outsider_id}, headers=auth(admin_token)
    )
    assert by_admin.status_code == 201

    completion = {"student_id": sid, "type": "course_completion", "booking_id": booking["id"]}
    assert client.post(url, json=completion, headers=teacher).status_code == 400  # not completed
    complete(client, approved_teacher, booking["id"])  # issues it automatically
    assert client.post(url, json=completion, headers=teacher).status_code == 409
    no_rank = {"student_id": sid, "type": "merit", "exam_id": 1}
    assert client.post(url, json=no_rank, headers=teacher).status_code == 422

    issued = client.get(f"{API}/certificates/issued", headers=teacher).json()["items"]
    assert sorted(c["type"] for c in issued) == ["course_completion", "participation"]


def test_only_admin_revokes_and_verification_shows_revoked(
    client: TestClient, admin_token: str, approved_teacher: dict
) -> None:
    student = register_student(client)
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])
    [cert] = my_certificates(client, student)
    url = f"{API}/admin/certificates/{cert['id']}/revoke"
    reason = {"reason": "Issued by mistake"}

    assert client.post(url, json=reason, headers=auth(approved_teacher["token"])).status_code == 403
    revoked = client.post(url, json=reason, headers=auth(admin_token)).json()
    assert revoked["status"] == "revoked" and revoked["revoke_reason"] == "Issued by mistake"
    assert client.post(url, json=reason, headers=auth(admin_token)).status_code == 400

    check = client.get(f"{API}/certificates/verify/{cert['number']}").json()
    assert check["status"] == "revoked" and check["valid"] is False and check["revoked_on"]

    pdf = client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(student))
    assert pdf.status_code == 200  # still downloadable, stamped REVOKED
    listing = client.get(
        f"{API}/admin/certificates", params={"status": "revoked"}, headers=auth(admin_token)
    ).json()
    assert [c["number"] for c in listing["items"]] == [cert["number"]]
    search = client.get(
        f"{API}/admin/certificates", params={"q": "asha"}, headers=auth(admin_token)
    ).json()
    assert search["total"] == 1


def test_unknown_numbers_and_other_peoples_certificates(
    client: TestClient, approved_teacher: dict
) -> None:
    assert client.get(f"{API}/certificates/verify/TH-2026-999999").status_code == 404
    student = register_student(client)
    other = register_student(client, email="other@example.com")
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])
    [cert] = my_certificates(client, student)
    assert (
        client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(other)).status_code == 404
    )
    teacher_view = client.get(
        f"{API}/certificates/{cert['id']}/pdf", headers=auth(approved_teacher["token"])
    )
    assert teacher_view.status_code == 200


def test_templates_images_and_preview(
    client: TestClient, admin_token: str, approved_teacher: dict
) -> None:
    admin = auth(admin_token)
    body = {
        "type": "course_completion",
        "name": "Blue",
        "layout": {"primary_color": "#123456", "title": "Certificate of Excellence"},
    }
    first = client.post(TEMPLATES, json=body, headers=admin).json()
    assert first["is_active"] and first["layout"]["accent_color"] == "#b7791f"
    second = client.post(TEMPLATES, json={**body, "name": "Gold"}, headers=admin).json()
    active = {t["name"]: t["is_active"] for t in client.get(TEMPLATES, headers=admin).json()}
    assert active == {"Blue": False, "Gold": True}  # one active template per type

    bad_colour = {**body, "layout": {"primary_color": "blue"}}
    assert client.post(TEMPLATES, json=bad_colour, headers=admin).status_code == 422

    logo_url = f"{TEMPLATES}/{second['id']}/images/logo"
    logo = client.put(
        logo_url, files={"file": ("logo.png", png_bytes(), "image/png")}, headers=admin
    )
    assert logo.json()["has_logo"] is True
    assert client.get(logo_url, headers=admin).content == png_bytes()
    not_image = client.put(
        f"{TEMPLATES}/{second['id']}/images/background",
        files={"file": ("bg.pdf", b"%PDF-1.4 x", "application/pdf")},
        headers=admin,
    )
    assert not_image.status_code == 400
    unknown = client.put(
        f"{TEMPLATES}/{second['id']}/images/stamp",
        files={"file": ("x.png", png_bytes(), "image/png")},
        headers=admin,
    )
    assert unknown.status_code == 404

    preview = client.get(f"{TEMPLATES}/{second['id']}/preview", headers=admin)
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF")
    assert client.delete(logo_url, headers=admin).json()["has_logo"] is False
    assert client.delete(f"{TEMPLATES}/{first['id']}", headers=admin).status_code == 204
    assert client.get(TEMPLATES, headers=auth(approved_teacher["token"])).status_code == 403


def test_teacher_signature_appears_on_certificates(
    client: TestClient, approved_teacher: dict
) -> None:
    teacher = auth(approved_teacher["token"])
    url = f"{API}/certificates/teacher-signature"
    assert client.get(url, headers=teacher).json() == {"has_signature": False}

    upload = client.put(url, files={"file": ("sig.png", png_bytes(), "image/png")}, headers=teacher)
    assert upload.json() == {"has_signature": True}
    assert client.get(f"{url}/image", headers=teacher).content == png_bytes()
    replaced = client.put(
        url, files={"file": ("sig.jpg", jpeg_bytes(), "image/jpeg")}, headers=teacher
    )
    assert replaced.status_code == 200
    wrong = client.put(
        url, files={"file": ("sig.pdf", b"%PDF-1.4", "application/pdf")}, headers=teacher
    )
    assert wrong.status_code == 400

    student = register_student(client)
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])
    [cert] = my_certificates(client, student)
    assert (
        client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(student)).status_code == 200
    )

    assert client.delete(url, headers=teacher).status_code == 204
    assert client.get(url, headers=teacher).json() == {"has_signature": False}


def test_non_latin_names_still_render(client: TestClient, approved_teacher: dict) -> None:
    response = client.post(
        f"{API}/auth/register/student",
        json={
            "name": "आशा रॉय",
            "email": "asha.hi@example.com",
            "phone": "9876500000",
            "password": PASSWORD,
        },
    )
    student = response.json()["access_token"]
    booking = book_and_accept(client, student, approved_teacher)
    complete(client, approved_teacher, booking["id"])
    [cert] = my_certificates(client, student)
    pdf = client.get(f"{API}/certificates/{cert['id']}/pdf", headers=auth(student))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
