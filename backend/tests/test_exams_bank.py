"""Question bank, bulk upload and test setup (Section 6.1)."""

from fastapi.testclient import TestClient

from tests.exams_helpers import (
    create_exam,
    create_question,
    exam_payload,
    file_question,
    fill,
    long_answer,
    mcq,
    multi,
    true_false,
)
from tests.factories import API, auth, complete_teacher_profile, register_teacher

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def test_every_question_type_can_be_saved(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    for body in (mcq(), multi(), true_false(), fill(), long_answer(), file_question()):
        saved = create_question(client, token, body)
        assert saved["type"] == body["type"]
    listed = client.get(f"{API}/questions", headers=auth(token)).json()
    assert listed["total"] == 6
    # The teacher sees the answers in their own bank.
    first_mcq = next(q for q in listed["items"] if q["type"] == "mcq_single")
    assert [o["is_correct"] for o in first_mcq["options"]] == [False, True, False]


def test_question_rules_per_type(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    two_correct = mcq(
        options=[{"text": "a", "is_correct": True}, {"text": "b", "is_correct": True}]
    )
    bad_true_false = true_false(options=[{"text": "Yes", "is_correct": True}, {"text": "No"}])
    no_answers = fill(accepted_answers=[])
    one_option = multi(options=[{"text": "2", "is_correct": True}])
    for body in (two_correct, bad_true_false, no_answers, one_option, mcq(marks="0")):
        response = client.post(f"{API}/questions", json=body, headers=auth(token))
        assert response.status_code == 422, body


def test_filters_facets_edit_and_delete(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    algebra = create_question(client, token, mcq())
    create_question(client, token, true_false())
    create_question(client, token, mcq(chapter="Geometry", text="How many sides has a hexagon?"))

    maths = client.get(f"{API}/questions", params={"subject": "maths"}, headers=auth(token)).json()
    assert maths["total"] == 2
    search = client.get(f"{API}/questions", params={"q": "hexagon"}, headers=auth(token)).json()
    assert search["total"] == 1
    facets = client.get(
        f"{API}/questions/facets", params={"subject": "Maths"}, headers=auth(token)
    ).json()
    assert facets["subjects"] == ["Maths", "Science"]
    assert facets["chapters"] == ["Algebra", "Geometry"]

    edited = client.put(
        f"{API}/questions/{algebra['id']}", json=mcq(text="What is 3 + 2?"), headers=auth(token)
    ).json()
    assert edited["text"] == "What is 3 + 2?"

    # Used by a (draft) test: deleting archives it, so the test keeps the question.
    exam = create_exam(client, token, [algebra["id"]])
    assert client.delete(f"{API}/questions/{algebra['id']}", headers=auth(token)).status_code == 204
    assert client.get(f"{API}/questions/{algebra['id']}", headers=auth(token)).status_code == 404
    detail = client.get(f"{API}/exams/{exam['id']}", headers=auth(token)).json()
    assert [q["id"] for q in detail["questions"]] == [algebra["id"]]


def test_teachers_cannot_see_each_others_questions(
    client: TestClient, approved_teacher: dict, admin_token: str
) -> None:
    question = create_question(client, approved_teacher["token"], mcq())
    other = register_teacher(client, email="other@example.com")
    assert client.get(f"{API}/questions/{question['id']}", headers=auth(other)).status_code == 404
    assert client.get(f"{API}/questions", headers=auth(other)).json()["total"] == 0


def test_only_approved_teachers_create_tests(client: TestClient) -> None:
    token = register_teacher(client)
    complete_teacher_profile(client, token)  # still pending verification
    create_question(client, token, mcq())  # preparing questions is fine
    response = client.post(f"{API}/exams", json=exam_payload(), headers=auth(token))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "teacher_not_approved"


def test_test_settings_are_validated(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    payload = exam_payload(duration_minutes=180)  # longer than the 2 h 5 min window
    assert client.post(f"{API}/exams", json=payload, headers=auth(token)).status_code == 422
    payload = exam_payload(negative_marking=True, negative_marks_per_wrong="0")
    assert client.post(f"{API}/exams", json=payload, headers=auth(token)).status_code == 422


def test_total_marks_follow_the_questions(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    q1 = create_question(client, token, mcq())
    q2 = create_question(client, token, long_answer())
    exam = create_exam(client, token, [q2["id"], q1["id"]])
    assert exam["total_marks"] == "7.00"
    assert [q["id"] for q in exam["questions"]] == [q2["id"], q1["id"]]
    duplicate = client.put(
        f"{API}/exams/{exam['id']}/questions",
        json={"question_ids": [q1["id"], q1["id"]]},
        headers=auth(token),
    )
    assert duplicate.status_code == 400


def test_bulk_upload_previews_errors_then_saves_valid_rows(
    client: TestClient, approved_teacher: dict
) -> None:
    token = approved_teacher["token"]
    for file_format in ("xlsx", "csv"):
        template = client.get(
            f"{API}/questions/bulk/template", params={"format": file_format}, headers=auth(token)
        )
        assert template.status_code == 200
        assert "attachment" in template.headers["content-disposition"]

    csv_text = (
        "Subject,Chapter,Question,Type,Option A,Option B,Option C,Option D,"
        "Correct Answer,Marks,Explanation\n"
        "Maths,Algebra,What is 2+3?,MCQ,4,5,6,,B,2,Because\n"
        'Maths,,Which are prime?,MCQ multiple,2,4,5,,"A, C",2,\n'
        "Science,,Sound is faster than light.,True/False,,,,,False,1,\n"
        "Geography,,Capital of India is ____.,Fill in the blank,,,,,New Delhi | Delhi,1,\n"
        ",,Explain photosynthesis.,Long answer,,,,,,5,\n"
        "Maths,,Bad type,Essay,,,,,,1,\n"
        "Maths,,No correct letter,MCQ,1,2,,,E,1,\n"
        "Maths,,Bad marks,Short answer,,,,,,two,\n"
    )
    preview = client.post(
        f"{API}/questions/bulk/preview",
        files={"file": ("questions.csv", csv_text.encode(), "text/csv")},
        data={"default_subject": "Biology"},
        headers=auth(token),
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["valid"] == 5 and body["invalid"] == 3
    errors = {row["row"]: row["errors"] for row in body["rows"] if row["errors"]}
    assert set(errors) == {7, 8, 9}
    assert 'Unknown type "Essay"' in errors[7]
    assert any("unknown option" in e for e in errors[8])
    assert errors[9] == ["Marks must be a number"]
    long_row = next(row for row in body["rows"] if row["row"] == 6)
    assert long_row["question"]["subject"] == "Biology"  # the default subject fills the gap

    valid = [row["question"] for row in body["rows"] if row["question"]]
    saved = client.post(f"{API}/questions/bulk", json={"questions": valid}, headers=auth(token))
    assert saved.status_code == 201 and saved.json() == {"created": 5}
    assert client.get(f"{API}/questions", headers=auth(token)).json()["total"] == 5


def test_bulk_upload_rejects_missing_columns(client: TestClient, approved_teacher: dict) -> None:
    response = client.post(
        f"{API}/questions/bulk/preview",
        files={"file": ("questions.csv", b"Question,Marks\nWhat?,1\n", "text/csv")},
        headers=auth(approved_teacher["token"]),
    )
    assert response.status_code == 400
    assert "Type" in response.json()["error"]["message"]


def test_question_image_is_private(client: TestClient, approved_teacher: dict) -> None:
    token = approved_teacher["token"]
    question = create_question(client, token, mcq())
    uploaded = client.post(
        f"{API}/questions/{question['id']}/image",
        files={"file": ("diagram.png", PNG, "image/png")},
        headers=auth(token),
    )
    assert uploaded.status_code == 200 and uploaded.json()["has_image"] is True
    image = client.get(f"{API}/questions/{question['id']}/image", headers=auth(token))
    assert image.status_code == 200 and image.content == PNG

    other = register_teacher(client, email="other@example.com")
    assert (
        client.get(f"{API}/questions/{question['id']}/image", headers=auth(other)).status_code
        == 404
    )
    pdf = client.post(
        f"{API}/questions/{question['id']}/image",
        files={"file": ("x.pdf", b"%PDF-1.4", "application/pdf")},
        headers=auth(token),
    )
    assert pdf.status_code == 400
