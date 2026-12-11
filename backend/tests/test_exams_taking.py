"""Taking a test (Section 6.2) and the exam checklist of Section 12."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from tests.exams_helpers import (
    answer,
    assign,
    create_exam,
    create_question,
    fill,
    iso,
    long_answer,
    mcq,
    multi,
    published_exam,
    set_attempt,
    start,
    submit,
    true_false,
)
from tests.factories import API, auth, book_and_accept, register_student, student_id


@pytest.fixture(autouse=True)
def certificate_hook_calls(monkeypatch) -> list[int]:
    calls: list[int] = []
    monkeypatch.setattr(
        "app.modules.certificates.hooks.on_exam_results_published",
        lambda db, exam: calls.append(exam.id),
    )
    return calls


@pytest.fixture
def student(client: TestClient, approved_teacher: dict) -> str:
    token = register_student(client)
    book_and_accept(client, token, approved_teacher)
    return token


def test_only_the_teachers_students_get_the_test(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    teacher = approved_teacher["token"]
    outsider = register_student(client, email="outsider@example.com")
    q = create_question(client, teacher, mcq())
    exam = create_exam(client, teacher, [q["id"]])

    # A draft is invisible to students.
    assert (
        client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(student)).status_code == 404
    )
    refused = client.post(
        f"{API}/exams/{exam['id']}/assign",
        json={"audience": {"student_ids": [student_id(client, outsider)]}},
        headers=auth(teacher),
    )
    assert refused.status_code == 400 and refused.json()["error"]["code"] == "not_your_student"

    published = assign(client, teacher, exam["id"], student_ids=[student_id(client, student)])
    assert published["newly_assigned"] == 1 and published["exam"]["status"] == "live"
    assert (
        client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(outsider)).status_code == 404
    )
    mine = client.get(
        f"{API}/exams/mine", params={"tab": "available"}, headers=auth(student)
    ).json()
    assert [c["id"] for c in mine] == [exam["id"]]

    notes = client.get(f"{API}/notifications", headers=auth(student)).json()["items"]
    assert notes[0]["title"] == "New test assigned"


def test_a_test_opens_only_inside_its_window(
    client: TestClient, approved_teacher: dict, student: str, db: Session
) -> None:
    later = utcnow() + timedelta(days=1)
    exam, _ = published_exam(
        client,
        approved_teacher["token"],
        [mcq()],
        starts_at=iso(later),
        ends_at=iso(later + timedelta(hours=2)),
    )
    overview = client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(student)).json()
    assert overview["status"] == "scheduled" and overview["can_start"] is False
    assert "opens at" in overview["blocked_reason"]
    upcoming = client.get(f"{API}/exams/mine", params={"tab": "upcoming"}, headers=auth(student))
    assert [c["id"] for c in upcoming.json()] == [exam["id"]]

    early = client.post(f"{API}/exams/{exam['id']}/attempts", headers=auth(student))
    assert early.status_code == 400 and early.json()["error"]["code"] == "exam_not_open"

    from tests.exams_helpers import set_exam

    now = utcnow()
    set_exam(db, exam["id"], starts_at=now - timedelta(hours=3), ends_at=now - timedelta(hours=1))
    late = client.post(f"{API}/exams/{exam['id']}/attempts", headers=auth(student))
    assert late.status_code == 400 and late.json()["error"]["code"] == "exam_closed"
    completed = client.get(f"{API}/exams/mine", params={"tab": "completed"}, headers=auth(student))
    assert [c["id"] for c in completed.json()] == [exam["id"]]


def test_correct_answers_never_reach_the_browser_before_submission(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    exam, questions = published_exam(
        client, approved_teacher["token"], [mcq(), fill(), true_false()]
    )
    overview = client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(student))
    state = start(client, student, exam["id"])
    refreshed = client.get(f"{API}/exams/attempts/{state['attempt_id']}", headers=auth(student))
    for payload in (overview.text, json.dumps(state), refreshed.text):
        for secret in (
            "is_correct",
            "accepted_answers",
            "explanation",
            "New Delhi",
            "Two plus three",
        ):
            assert secret not in payload


def test_full_attempt_with_auto_save_refresh_and_grading(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    exam, (q_mcq, q_multi, q_tf, q_fill) = published_exam(
        client, approved_teacher["token"], [mcq(), multi(), true_false(), fill()]
    )
    state = start(client, student, exam["id"])
    attempt_id = state["attempt_id"]
    assert state["remaining_seconds"] > 29 * 60

    answer(
        client,
        student,
        attempt_id,
        q_mcq["id"],
        selected_option_ids=[option_id(state, q_mcq["id"], "5")],
    )
    answer(
        client,
        student,
        attempt_id,
        q_multi["id"],
        selected_option_ids=[option_id(state, q_multi["id"], "2")],
    )
    answer(
        client,
        student,
        attempt_id,
        q_tf["id"],
        selected_option_ids=[option_id(state, q_tf["id"], "True")],
    )
    answer(
        client,
        student,
        attempt_id,
        q_fill["id"],
        text_answer="  new   delhi ",
        marked_for_review=True,
    )

    # A page refresh (or starting again) returns the same attempt, timer and answers.
    again = start(client, student, exam["id"])
    assert again["attempt_id"] == attempt_id and again["deadline_at"] == state["deadline_at"]
    saved = {a["question_id"]: a for a in again["answers"]}
    assert saved[q_fill["id"]]["text_answer"] == "new   delhi"
    assert saved[q_fill["id"]]["marked_for_review"] is True

    two = client.put(
        f"{API}/exams/attempts/{attempt_id}/answers/{q_mcq['id']}",
        json={
            "selected_option_ids": [
                option_id(state, q_mcq["id"], "4"),
                option_id(state, q_mcq["id"], "5"),
            ]
        },
        headers=auth(student),
    )
    assert two.status_code == 400  # single-choice question

    result = submit(client, student, attempt_id)
    assert result == {"attempt_id": attempt_id, "status": "evaluated", "result_visible": True}
    again_submit = client.post(f"{API}/exams/attempts/{attempt_id}/submit", headers=auth(student))
    assert again_submit.status_code == 400  # no re-entry
    blocked = client.put(
        f"{API}/exams/attempts/{attempt_id}/answers/{q_mcq['id']}",
        json={"selected_option_ids": []},
        headers=auth(student),
    )
    assert blocked.json()["error"]["code"] == "attempt_closed"

    card = client.get(f"{API}/exams/attempts/{attempt_id}/result", headers=auth(student)).json()
    # 2 (mcq) + 0 (multi: only one of two right) + 1 (true/false) + 1 (fill) = 4 of 6
    assert Decimal(card["score"]) == Decimal("4")
    assert (card["correct_count"], card["wrong_count"], card["unanswered_count"]) == (3, 1, 0)
    assert card["passed"] is True and card["rank"] == 1 and card["ranked_students"] == 1
    review = {item["question_id"]: item for item in card["review"]}
    assert review[q_multi["id"]]["outcome"] == "wrong"
    assert review[q_fill["id"]]["accepted_answers"] == ["New Delhi", "Delhi"]
    assert review[q_mcq["id"]]["explanation"] == "Two plus three is five."


def option_id(state: dict, question_id: int, text: str) -> int:
    question = next(q for q in state["questions"] if q["id"] == question_id)
    return next(o["id"] for o in question["options"] if o["text"] == text)


def test_negative_marking_and_totals(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    exam, (right, wrong, _skipped) = published_exam(
        client,
        approved_teacher["token"],
        [
            mcq(),
            mcq(text="What is 3 + 3?", options=[{"text": "6", "is_correct": True}, {"text": "7"}]),
            mcq(text="Skip me"),
        ],
        negative_marking=True,
        negative_marks_per_wrong="0.5",
    )
    state = start(client, student, exam["id"])
    answer(
        client,
        student,
        state["attempt_id"],
        right["id"],
        selected_option_ids=[option_id(state, right["id"], "5")],
    )
    answer(
        client,
        student,
        state["attempt_id"],
        wrong["id"],
        selected_option_ids=[option_id(state, wrong["id"], "7")],
    )
    submit(client, student, state["attempt_id"])
    card = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(student)
    ).json()
    assert Decimal(card["score"]) == Decimal("1.5")  # 2 - 0.5 + 0
    assert card["total_marks"] == "6.00" and card["percentage"] == 25.0


def test_timer_is_kept_by_the_server_and_auto_submits(
    client: TestClient, approved_teacher: dict, student: str, db: Session
) -> None:
    exam, (q,) = published_exam(client, approved_teacher["token"], [mcq()])
    state = start(client, student, exam["id"])
    answer(
        client,
        student,
        state["attempt_id"],
        q["id"],
        selected_option_ids=[option_id(state, q["id"], "5")],
    )

    set_attempt(db, state["attempt_id"], deadline_at=utcnow() - timedelta(minutes=1))
    late_save = client.put(
        f"{API}/exams/attempts/{state['attempt_id']}/answers/{q['id']}",
        json={"selected_option_ids": [option_id(state, q["id"], "4")]},
        headers=auth(student),
    )
    assert late_save.status_code == 400 and late_save.json()["error"]["code"] == "time_up"
    refreshed = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}", headers=auth(student)
    ).json()
    assert refreshed["status"] == "evaluated" and refreshed["remaining_seconds"] == 0
    card = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(student)
    ).json()
    assert card["submit_reason"] == "time_up" and Decimal(card["score"]) == Decimal("2")


def test_one_attempt_unless_re_attempts_are_allowed(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    teacher = approved_teacher["token"]
    single, _ = published_exam(client, teacher, [mcq()])
    submit(client, student, start(client, student, single["id"])["attempt_id"])
    again = client.post(f"{API}/exams/{single['id']}/attempts", headers=auth(student))
    assert again.status_code == 400 and again.json()["error"]["code"] == "no_attempts_left"

    retry, _ = published_exam(client, teacher, [mcq()], title="Retry allowed", max_attempts=2)
    first = start(client, student, retry["id"])
    submit(client, student, first["attempt_id"])
    second = start(client, student, retry["id"])
    assert second["attempt_number"] == 2 and second["attempt_id"] != first["attempt_id"]


def test_tab_switches_auto_submit_after_the_limit(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    exam, _ = published_exam(client, approved_teacher["token"], [mcq()], max_tab_switches=1)
    state = start(client, student, exam["id"])
    url = f"{API}/exams/attempts/{state['attempt_id']}/tab-switch"
    first = client.post(url, headers=auth(student)).json()
    assert first == {"tab_switch_count": 1, "max_tab_switches": 1, "submitted": False}
    second = client.post(url, headers=auth(student)).json()
    assert second["submitted"] is True
    card = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}/result", headers=auth(student)
    ).json()
    assert card["submit_reason"] == "tab_switches" and card["status"] == "evaluated"


def test_shuffled_order_is_per_attempt_and_complete(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    questions = [mcq(text=f"Question {i}") for i in range(6)]
    exam, created = published_exam(
        client, approved_teacher["token"], questions, shuffle_questions=True, shuffle_options=True
    )
    state = start(client, student, exam["id"])
    assert sorted(q["id"] for q in state["questions"]) == sorted(q["id"] for q in created)
    assert [q["number"] for q in state["questions"]] == list(range(1, 7))
    refreshed = client.get(
        f"{API}/exams/attempts/{state['attempt_id']}", headers=auth(student)
    ).json()
    assert refreshed["questions"] == state["questions"]  # the order is fixed for this attempt


def test_overdue_fees_block_starting(
    client: TestClient, approved_teacher: dict, student: str, monkeypatch
) -> None:
    exam, _ = published_exam(client, approved_teacher["token"], [mcq()])
    monkeypatch.setattr("app.modules.payments.access.is_blocked_for_overdue", lambda db, sid: True)
    overview = client.get(f"{API}/exams/{exam['id']}/overview", headers=auth(student)).json()
    assert overview["can_start"] is False and "overdue" in overview["blocked_reason"]
    response = client.post(f"{API}/exams/{exam['id']}/attempts", headers=auth(student))
    assert response.status_code == 403 and response.json()["error"]["code"] == "fees_overdue"


def test_questions_lock_once_the_test_opens(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    teacher = approved_teacher["token"]
    exam, (q,) = published_exam(client, teacher, [mcq()])
    extra = create_question(client, teacher, long_answer())
    locked = client.put(
        f"{API}/exams/{exam['id']}/questions",
        json={"question_ids": [q["id"], extra["id"]]},
        headers=auth(teacher),
    )
    assert locked.status_code == 400 and locked.json()["error"]["code"] == "exam_locked"
    edit = client.put(f"{API}/questions/{q['id']}", json=mcq(text="Changed"), headers=auth(teacher))
    assert edit.status_code == 400 and edit.json()["error"]["code"] == "question_locked"
    listed = client.get(f"{API}/questions/{q['id']}", headers=auth(teacher)).json()
    assert listed["locked"] is True
    copy = client.post(f"{API}/questions/{q['id']}/duplicate", headers=auth(teacher))
    assert copy.status_code == 201 and copy.json()["locked"] is False
    settings_change = client.put(
        f"{API}/exams/{exam['id']}", json={**_settings(exam), "title": "New"}, headers=auth(teacher)
    )
    assert settings_change.status_code == 400
    assert client.delete(f"{API}/exams/{exam['id']}", headers=auth(teacher)).status_code == 400


def _settings(exam: dict) -> dict:
    keys = (
        "title",
        "subject",
        "chapter",
        "instructions",
        "duration_minutes",
        "starts_at",
        "ends_at",
        "pass_marks",
        "negative_marking",
        "negative_marks_per_wrong",
        "shuffle_questions",
        "shuffle_options",
        "result_release",
        "show_correct_answers",
        "max_attempts",
        "max_tab_switches",
    )
    return {k: exam[k] for k in keys}


def test_student_sees_question_images_only_once_the_test_opens(
    client: TestClient, approved_teacher: dict, student: str
) -> None:
    teacher = approved_teacher["token"]
    q = create_question(client, teacher, mcq())
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 16
    client.post(
        f"{API}/questions/{q['id']}/image",
        files={"file": ("a.png", png, "image/png")},
        headers=auth(teacher),
    )
    later = utcnow() + timedelta(days=1)
    exam = create_exam(
        client, teacher, [q["id"]], starts_at=iso(later), ends_at=iso(later + timedelta(hours=1))
    )
    assign(client, teacher, exam["id"])
    assert client.get(f"{API}/questions/{q['id']}/image", headers=auth(student)).status_code == 404

    open_exam = create_exam(client, teacher, [q["id"]], title="Open now")
    assign(client, teacher, open_exam["id"])
    assert client.get(f"{API}/questions/{q['id']}/image", headers=auth(student)).status_code == 200
