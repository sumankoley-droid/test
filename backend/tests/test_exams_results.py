"""Evaluation and results (Section 6.3), admin oversight, and the exam jobs."""

from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.modules.exams.jobs import advance_exams, remind_upcoming_exams
from app.modules.notifications.models import Notification, OutboundMessage
from tests.exams_helpers import (
    answer,
    file_question,
    iso,
    long_answer,
    mcq,
    published_exam,
    set_exam,
    start,
    submit,
)
from tests.factories import API, auth, book_and_accept, register_student, student_id

PDF = b"%PDF-1.4 working"


@pytest.fixture(autouse=True)
def certificate_hook_calls(monkeypatch) -> list[int]:
    calls: list[int] = []
    monkeypatch.setattr(
        "app.modules.certificates.hooks.on_exam_results_published",
        lambda db, exam: calls.append(exam.id),
    )
    return calls


@pytest.fixture
def students(client: TestClient, approved_teacher: dict) -> list[str]:
    tokens = []
    for email in ("asha@example.com", "ravi@example.com"):
        token = register_student(client, email=email)
        book_and_accept(client, token, approved_teacher)
        tokens.append(token)
    return tokens


def _pick(state: dict, question_id: int, text: str) -> list[int]:
    question = next(q for q in state["questions"] if q["id"] == question_id)
    return [next(o["id"] for o in question["options"] if o["text"] == text)]


def _close(db: Session, exam_id: int) -> None:
    now = utcnow()
    set_exam(db, exam_id, starts_at=now - timedelta(hours=3), ends_at=now - timedelta(minutes=1))


def test_results_stay_hidden_until_the_teacher_publishes(
    client: TestClient,
    approved_teacher: dict,
    students: list[str],
    db: Session,
    certificate_hook_calls: list[int],
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")  # so parent emails are queued
    teacher = approved_teacher["token"]
    asha, ravi = students
    db.expire_all()
    from app.modules.users.models import User

    asha_user = db.get(User, student_id(client, asha))
    asha_user.parent_email = "parent@example.com"
    db.commit()

    exam, (q,) = published_exam(client, teacher, [mcq()], result_release="on_publish")
    for token, choice in ((asha, "5"), (ravi, "4")):
        state = start(client, token, exam["id"])
        answer(
            client,
            token,
            state["attempt_id"],
            q["id"],
            selected_option_ids=_pick(state, q["id"], choice),
        )
        submitted = submit(client, token, state["attempt_id"])
        assert submitted["status"] == "evaluated" and submitted["result_visible"] is False

    hidden = client.get(
        f"{API}/exams/attempts/{submitted['attempt_id']}/result", headers=auth(ravi)
    ).json()
    assert hidden["result_visible"] is False and hidden["score"] is None and hidden["review"] == []
    assert "publish" in hidden["message"]
    early = client.post(f"{API}/exams/{exam['id']}/publish-results", headers=auth(teacher))
    assert early.status_code == 400 and early.json()["error"]["code"] == "exam_not_closed"

    _close(db, exam["id"])
    detail = client.get(f"{API}/exams/{exam['id']}", headers=auth(teacher)).json()
    assert detail["status"] == "closed" and detail["can_publish_results"] is True
    published = client.post(f"{API}/exams/{exam['id']}/publish-results", headers=auth(teacher))
    assert published.status_code == 200 and published.json()["status"] == "results_published"
    assert certificate_hook_calls == [exam["id"]]
    again = client.post(f"{API}/exams/{exam['id']}/publish-results", headers=auth(teacher))
    assert again.status_code == 409 and certificate_hook_calls == [exam["id"]]

    shown = client.get(
        f"{API}/exams/attempts/{submitted['attempt_id']}/result", headers=auth(ravi)
    ).json()
    assert shown["result_visible"] is True and shown["rank"] == 2 and shown["passed"] is False
    db.expire_all()
    titles = db.scalars(
        select(Notification.title).where(Notification.user_id == student_id(client, ravi))
    ).all()
    assert "Test results published" in titles
    parent_mail = db.scalars(
        select(OutboundMessage).where(OutboundMessage.recipient == "parent@example.com")
    ).all()
    assert len(parent_mail) == 1 and "Test result" in parent_mail[0].subject


def test_manual_marking_then_instant_results_are_finalised_once(
    client: TestClient,
    approved_teacher: dict,
    students: list[str],
    db: Session,
    certificate_hook_calls: list[int],
) -> None:
    teacher = approved_teacher["token"]
    asha, _ravi = students
    exam, (q_mcq, q_long) = published_exam(client, teacher, [mcq(), long_answer()])
    state = start(client, asha, exam["id"])
    answer(
        client,
        asha,
        state["attempt_id"],
        q_mcq["id"],
        selected_option_ids=_pick(state, q_mcq["id"], "5"),
    )
    answer(
        client, asha, state["attempt_id"], q_long["id"], text_answer="Angles on a straight line..."
    )
    submitted = submit(client, asha, state["attempt_id"])
    assert submitted["status"] == "submitted"  # waits for the teacher

    waiting = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(asha)
    ).json()
    assert waiting["result_visible"] is False and "being marked" in waiting["message"]
    teacher_notes = client.get(f"{API}/notifications", headers=auth(teacher)).json()["items"]
    assert teacher_notes[0]["title"] == "Test submitted: needs marking"

    pending = client.get(f"{API}/exams/evaluations", headers=auth(teacher)).json()
    assert len(pending) == 1 and pending[0]["question_id"] == q_long["id"]
    answer_id = pending[0]["answer_id"]
    too_many = client.put(
        f"{API}/exams/answers/{answer_id}/grade", json={"marks": "6"}, headers=auth(teacher)
    )
    assert too_many.status_code == 400
    graded = client.put(
        f"{API}/exams/answers/{answer_id}/grade",
        json={"marks": "3.5", "comment": "Good start"},
        headers=auth(teacher),
    ).json()
    assert graded["attempt_status"] == "evaluated" and Decimal(graded["attempt_score"]) == Decimal(
        "5.5"
    )
    assert client.get(f"{API}/exams/evaluations", headers=auth(teacher)).json() == []

    card = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(asha)
    ).json()
    assert card["result_visible"] is True and Decimal(card["score"]) == Decimal("5.5")
    long_item = next(i for i in card["review"] if i["question_id"] == q_long["id"])
    assert long_item["teacher_comment"] == "Good start" and long_item["outcome"] == "wrong"

    # When the window ends, the job closes the test and finalises it exactly once.
    assert certificate_hook_calls == []
    _close(db, exam["id"])
    advance_exams(db, utcnow())
    db.commit()
    advance_exams(db, utcnow())
    db.commit()
    assert certificate_hook_calls == [exam["id"]]
    detail = client.get(f"{API}/exams/{exam['id']}", headers=auth(teacher)).json()
    assert detail["status"] == "results_published"
    regrade = client.put(
        f"{API}/exams/answers/{answer_id}/grade", json={"marks": "5"}, headers=auth(teacher)
    )
    assert regrade.status_code == 400


def test_job_submits_expired_attempts(
    client: TestClient, approved_teacher: dict, students: list[str], db: Session
) -> None:
    asha, _ = students
    exam, _ = published_exam(client, approved_teacher["token"], [mcq()])
    state = start(client, asha, exam["id"])
    from tests.exams_helpers import set_attempt

    set_attempt(db, state["attempt_id"], deadline_at=utcnow() - timedelta(minutes=2))
    advance_exams(db, utcnow())
    db.commit()
    card = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(asha)
    ).json()
    assert card["status"] == "evaluated" and card["submit_reason"] == "time_up"


def test_analysis_excel_and_result_card(
    client: TestClient, approved_teacher: dict, students: list[str]
) -> None:
    teacher = approved_teacher["token"]
    asha, ravi = students
    exam, (q1, q2) = published_exam(client, teacher, [mcq(), mcq(text="Second")])
    for token, (a1, a2) in ((asha, ("5", "5")), (ravi, ("5", "4"))):
        state = start(client, token, exam["id"])
        answer(
            client,
            token,
            state["attempt_id"],
            q1["id"],
            selected_option_ids=_pick(state, q1["id"], a1),
        )
        answer(
            client,
            token,
            state["attempt_id"],
            q2["id"],
            selected_option_ids=_pick(state, q2["id"], a2),
        )
        submit(client, token, state["attempt_id"])

    report = client.get(f"{API}/exams/{exam['id']}/analysis", headers=auth(teacher)).json()
    summary = report["summary"]
    assert (summary["assigned"], summary["attempted"], summary["evaluated"]) == (2, 2, 2)
    assert Decimal(summary["average_score"]) == Decimal("3")
    assert Decimal(summary["highest_score"]) == Decimal("4") and Decimal(
        summary["lowest_score"]
    ) == Decimal("2")
    assert summary["pass_percentage"] == 100.0
    ranks = {row["email"]: row["rank"] for row in report["students"]}
    assert ranks == {"asha@example.com": 1, "ravi@example.com": 2}
    difficulty = {q["question_id"]: q["percent_wrong"] for q in report["questions"]}
    assert difficulty == {q1["id"]: 0.0, q2["id"]: 50.0}

    excel = client.get(f"{API}/exams/{exam['id']}/analysis.xlsx", headers=auth(teacher))
    assert excel.status_code == 200 and excel.content[:2] == b"PK"

    attempt_id = next(
        r["attempt_id"] for r in report["students"] if r["email"] == "asha@example.com"
    )
    pdf = client.get(f"{API}/exams/attempts/{attempt_id}/result-card.pdf", headers=auth(asha))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    other = client.get(f"{API}/exams/attempts/{attempt_id}/result-card.pdf", headers=auth(ravi))
    assert other.status_code == 404
    review = client.get(f"{API}/exams/attempts/{attempt_id}/review", headers=auth(teacher)).json()
    assert review["student_name"] == "Asha Roy" and len(review["review"]) == 2


def test_progress_over_time_and_by_subject(
    client: TestClient, approved_teacher: dict, students: list[str]
) -> None:
    teacher = approved_teacher["token"]
    asha, _ = students
    for title, choice in (("Test A", "5"), ("Test B", "4")):
        exam, (q,) = published_exam(client, teacher, [mcq()], title=title)
        state = start(client, asha, exam["id"])
        answer(
            client,
            asha,
            state["attempt_id"],
            q["id"],
            selected_option_ids=_pick(state, q["id"], choice),
        )
        submit(client, asha, state["attempt_id"])
    progress = client.get(f"{API}/exams/progress", headers=auth(asha)).json()
    assert [p["percentage"] for p in progress["points"]] == [100.0, 0.0]
    assert progress["subjects"] == [
        {"subject": "Maths", "tests": 2, "average_percentage": 50.0, "best_percentage": 100.0}
    ]


def test_file_answers_and_who_can_open_them(
    client: TestClient, approved_teacher: dict, students: list[str]
) -> None:
    teacher = approved_teacher["token"]
    asha, ravi = students
    exam, (q,) = published_exam(client, teacher, [file_question()])
    state = start(client, asha, exam["id"])
    url = f"{API}/exams/attempts/{state['attempt_id']}/answers/{q['id']}/file"
    saved = client.post(
        url, files={"file": ("working.pdf", PDF, "application/pdf")}, headers=auth(asha)
    )
    assert saved.status_code == 200 and saved.json()["file_name"] == "working.pdf"
    submit(client, asha, state["attempt_id"])

    item = client.get(f"{API}/exams/evaluations", headers=auth(teacher)).json()[0]
    assert item["file_name"] == "working.pdf"
    file_url = f"{API}/exams/answers/{item['answer_id']}/file"
    assert client.get(file_url, headers=auth(teacher)).content == PDF
    assert client.get(file_url, headers=auth(asha)).status_code == 200
    assert client.get(file_url, headers=auth(ravi)).status_code == 404


def test_admin_lists_and_removes_an_inappropriate_test(
    client: TestClient, approved_teacher: dict, students: list[str], admin_token: str
) -> None:
    teacher = approved_teacher["token"]
    asha, _ = students
    exam, _ = published_exam(client, teacher, [mcq()])
    start(client, asha, exam["id"])

    listed = client.get(f"{API}/admin/exams", headers=auth(admin_token)).json()
    assert listed["total"] == 1 and listed["items"][0]["teacher_name"] == "Ravi Sen"
    assert client.get(f"{API}/admin/exams", headers=auth(teacher)).status_code == 403
    refused = client.post(
        f"{API}/admin/exams/{exam['id']}/remove", json={"reason": "no"}, headers=auth(admin_token)
    )
    assert refused.status_code == 422
    removed = client.post(
        f"{API}/admin/exams/{exam['id']}/remove",
        json={"reason": "Copied from a paid test series"},
        headers=auth(admin_token),
    ).json()
    assert removed["removed"] is True

    assert client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(asha)).status_code == 404
    assert (
        client.get(f"{API}/exams/mine", params={"tab": "available"}, headers=auth(asha)).json()
        == []
    )
    teacher_notes = client.get(f"{API}/notifications", headers=auth(teacher)).json()["items"]
    assert teacher_notes[0]["title"] == "Test removed by admin"
    detail = client.get(f"{API}/exams/{exam['id']}", headers=auth(teacher)).json()
    assert detail["removed"] is True and detail["editable"] is False
    assert detail["pending_evaluation"] == 0  # the closed attempt is not waiting for marks
    analysis = client.get(f"{API}/admin/exams/{exam['id']}/analysis", headers=auth(admin_token))
    assert analysis.status_code == 200


def test_reminder_goes_out_once_an_hour_before(
    client: TestClient, approved_teacher: dict, students: list[str], db: Session
) -> None:
    soon = utcnow() + timedelta(minutes=40)
    exam, _ = published_exam(
        client,
        approved_teacher["token"],
        [mcq()],
        starts_at=iso(soon),
        ends_at=iso(soon + timedelta(hours=1)),
    )
    for _ in range(2):
        remind_upcoming_exams(db, utcnow())
        db.commit()
    reminders = db.scalars(
        select(Notification).where(Notification.title == "Test starting soon")
    ).all()
    assert len(reminders) == 2  # one per student, sent once
    assert {r.link for r in reminders} == {f"/student/tests/{exam['id']}"}
