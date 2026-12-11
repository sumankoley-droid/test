"""TutorNest system test: runs the spec's testing checklist (Tuition Management System.docx,
Section 12), plus page and background-job checks, against a RUNNING deployment, and writes an
Excel report.

Run it against a THROWAWAY database. It creates users, bookings, classes, tests and payments,
and moves class and test times into the past directly in the database (the only way to check
time-based rules, such as the 48-hour attendance window, without waiting).

    cd backend
    set DATABASE_URL=mysql+pymysql://USER:PASS@127.0.0.1:3306/tutornest_qa?charset=utf8mb4
    set PUBLIC_APP_URL=http://127.0.0.1:3100
    .venv\\Scripts\\python ..\\qa\\system_tests.py --web http://127.0.0.1:3100 ^
        --admin-email qa-admin@example.com --admin-password ...

The API behind --web must use the same DATABASE_URL and PUBLIC_APP_URL, and PAYMENT_GATEWAY=fake.
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import subprocess
import sys
import time
import traceback
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

if not os.environ.get("DATABASE_URL"):
    sys.exit("Set DATABASE_URL to the throwaway test database the API under test uses.")

import httpx  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db import models as _models  # noqa: E402,F401
from app.db.session import SessionLocal  # noqa: E402
from app.modules.classes.models import LiveClass  # noqa: E402
from app.modules.exams.models import Exam, ExamAttempt  # noqa: E402
from sqlalchemy import text, update  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
RUN = datetime.now().strftime("%H%M%S")
PASSWORD = "Qa-Str0ng-pass!"
ZOOM = "https://zoom.us/j/1234567890"
PROFILE = {
    "subjects": ["Maths", "Physics"],
    "classes": ["Class 10 CBSE"],
    "qualification": "M.Sc. Mathematics",
    "experience_years": 5,
    "monthly_fee": "2500",
    "mode": "both",
    "city": "Kolkata",
    "area": "Salt Lake",
    "bio": "QA test teacher.",
}


# ---------------------------------------------------------------- framework


class Fail(Exception):
    def __init__(self, actual: str, evidence: str = "") -> None:
        super().__init__(actual)
        self.actual = actual
        self.evidence = evidence


class SetupError(Exception):
    pass


@dataclass
class Case:
    id: str
    module: str
    title: str
    steps: str
    expected: str
    func: Callable[[Ctx], tuple[str, str]]
    actual: str = ""
    status: str = "Not run"
    evidence: str = ""
    seconds: float = 0.0


CASES: list[Case] = []


def case(case_id: str, module: str, title: str, steps: str, expected: str):
    def register(func: Callable[[Ctx], tuple[str, str]]):
        CASES.append(Case(case_id, module, title, steps, expected, func))
        return func

    return register


def check(condition: object, actual_if_false: str, evidence: str = "") -> None:
    if not condition:
        raise Fail(actual_if_false, evidence)


def need(response: httpx.Response, codes: int | tuple[int, ...], what: str) -> httpx.Response:
    codes = (codes,) if isinstance(codes, int) else codes
    if response.status_code not in codes:
        raise SetupError(f"{what}: HTTP {response.status_code} {response.text[:300]}")
    return response


def short(response: httpx.Response) -> str:
    try:
        body = response.json()
        message = body.get("error", {}).get("message") if isinstance(body, dict) else None
    except ValueError:
        message = None
    return f"HTTP {response.status_code}" + (f" ({message})" if message else "")


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def iso(dt: datetime) -> str:
    """Naive UTC -> ISO 8601 with Z."""
    return dt.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")


def items(data: object) -> list:
    return data.get("items", []) if isinstance(data, dict) else list(data)


def run_job(name: str | None = None) -> int:
    args = [sys.executable, "-m", "app.jobs", "--once"] + (["--job", name] if name else [])
    return subprocess.run(args, cwd=BACKEND, env=os.environ.copy(), capture_output=True).returncode


def db_update(model, row_id: int, **values) -> None:
    with SessionLocal() as db:
        db.execute(update(model).where(model.id == row_id).values(**values))
        db.commit()


def pdf_text(data: bytes) -> str:
    """Text drawn in a PDF. ReportLab streams are ASCII85 + Flate encoded and end with
    '~>endstream' (no newline before 'endstream')."""
    out = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        raw = match.group(1).strip()
        for decode in (
            lambda b: zlib.decompress(b),
            lambda b: zlib.decompress(base64.a85decode(b.removesuffix(b"~>"), adobe=False)),
            lambda b: b,
        ):
            try:
                out.append(decode(raw).decode("latin-1", errors="ignore"))
                break
            except Exception:  # noqa: BLE001 - try the next decoding
                continue
    return "\n".join(out)


class Actor:
    """A browser-like session (cookies) talking to the web app, which proxies /api to FastAPI."""

    def __init__(self, web: str, name: str) -> None:
        self.c = httpx.Client(base_url=web, timeout=90, follow_redirects=False)
        self.name = name
        self.user: dict = {}
        self.profile_id: int | None = None

    @property
    def id(self) -> int:
        return self.user["id"]

    def call(self, method: str, path: str, **kwargs) -> httpx.Response:
        return self.c.request(method, f"/api/v1{path}", **kwargs)

    def page(self, path: str) -> httpx.Response:
        return self.c.get(path)


@dataclass
class Ctx:
    web: str
    admin: Actor
    anon: Actor
    phones: int = 0
    ids: dict = field(default_factory=dict)  # shared fixtures created during the run

    def phone(self) -> str:
        self.phones += 1
        return f"9{RUN}{self.phones:03d}"

    def email(self, tag: str) -> str:
        return f"{tag}.{RUN}@example.com"

    def student(self, tag: str) -> Actor:
        s = Actor(self.web, f"QA Student {tag} {RUN}")
        r = need(
            s.call(
                "POST",
                "/auth/register/student",
                json={
                    "name": s.name,
                    "email": self.email(f"student-{tag}"),
                    "phone": self.phone(),
                    "password": PASSWORD,
                },
            ),
            201,
            f"register student {tag}",
        )
        s.user = r.json()["user"]
        return s

    def teacher(self, tag: str, *, approve: bool = True) -> Actor:
        t = Actor(self.web, f"QA Teacher {tag} {RUN}")
        r = need(
            t.call(
                "POST",
                "/auth/register/teacher",
                json={
                    "name": t.name,
                    "email": self.email(f"teacher-{tag}"),
                    "phone": self.phone(),
                    "password": PASSWORD,
                },
            ),
            201,
            f"register teacher {tag}",
        )
        t.user = r.json()["user"]
        t.profile_id = need(t.call("PUT", "/teachers/me/profile", json=PROFILE), 200, "profile").json()["id"]
        if approve:
            need(self.admin.call("POST", f"/admin/teachers/{t.profile_id}/approve"), 200, "approve")
        return t

    def book(self, student: Actor, teacher: Actor, *, accept: bool = True, plan: str = "monthly") -> dict:
        start = (datetime.now(IST).date() + timedelta(days=1)).isoformat()
        r = need(
            student.call(
                "POST",
                "/bookings",
                json={
                    "teacher_id": teacher.profile_id,
                    "subject": "Maths",
                    "class_level": "Class 10",
                    "mode": "online",
                    "preferred_days": ["mon", "wed"],
                    "preferred_time": "5 PM - 6 PM",
                    "start_date": start,
                },
            ),
            201,
            "booking",
        )
        booking = r.json()
        if accept:
            booking = need(
                teacher.call("POST", f"/bookings/{booking['id']}/accept", json={"note": None, "fee_plan": plan}),
                200,
                "accept booking",
            ).json()
        return booking

    def schedule(
        self,
        teacher: Actor,
        start: datetime,
        minutes: int = 30,
        students: tuple = (),
        url: str = ZOOM,
        title: str = "QA class",
    ) -> httpx.Response:
        return teacher.call(
            "POST",
            "/classes",
            json={
                "title": title,
                "topic": "QA",
                "subject": "Maths",
                "starts_at": iso(start),
                "duration_minutes": minutes,
                "platform": "google_meet" if "meet.google" in url else "zoom",
                "meeting_url": url,
                "meeting_id": None,
                "passcode": None,
                "auto_create_link": False,
                "audience": {"all_students": False, "student_ids": [s.id for s in students], "batch_ids": []},
                "notes": None,
                "repeat": None,
            },
        )

    @staticmethod
    def class_id(response: httpx.Response) -> int:
        data = response.json()
        if isinstance(data, list):
            return data[0]["id"]
        if "classes" in data:
            return data["classes"][0]["id"]
        return data["id"]

    def question(self, teacher: Actor, marks: int = 2, correct: str = "4", wrong: str = "5") -> int:
        r = need(
            teacher.call(
                "POST",
                "/questions",
                json={
                    "subject": "Maths",
                    "chapter": "Algebra",
                    "type": "mcq_single",
                    "text": f"QA question ({marks} marks)",
                    "marks": str(marks),
                    "explanation": "QA explanation text",
                    "options": [{"text": correct, "is_correct": True}, {"text": wrong, "is_correct": False}],
                    "accepted_answers": [],
                },
            ),
            201,
            "add question",
        )
        return r.json()["id"]

    def exam(
        self,
        teacher: Actor,
        question_ids: list[int],
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        release: str = "instant",
        attempts: int = 1,
        negative: str | None = None,
        title: str = "QA test",
    ) -> int:
        now = utcnow()
        r = need(
            teacher.call(
                "POST",
                "/exams",
                json={
                    "title": title,
                    "subject": "Maths",
                    "chapter": "Algebra",
                    "instructions": "Answer all questions.",
                    "duration_minutes": 30,
                    "starts_at": iso(start or now - timedelta(minutes=1)),
                    "ends_at": iso(end or now + timedelta(hours=2)),
                    "pass_marks": "1",
                    "negative_marking": negative is not None,
                    "negative_marks_per_wrong": negative or "0",
                    "shuffle_questions": False,
                    "shuffle_options": False,
                    "result_release": release,
                    "show_correct_answers": True,
                    "max_attempts": attempts,
                    "max_tab_switches": 3,
                },
            ),
            201,
            "create test",
        )
        exam_id = r.json()["id"]
        need(teacher.call("PUT", f"/exams/{exam_id}/questions", json={"question_ids": question_ids}), 200, "questions")
        need(
            teacher.call(
                "POST",
                f"/exams/{exam_id}/assign",
                json={"audience": {"all_students": True, "student_ids": [], "batch_ids": []}},
            ),
            200,
            "assign test",
        )
        return exam_id

    @staticmethod
    def option_id(state: dict, question_id: int, option_text: str) -> int:
        question = next(q for q in state["questions"] if q["id"] == question_id)
        return next(o["id"] for o in question["options"] if o["text"] == option_text)


# ---------------------------------------------------------------- teachers and bookings

M_TB = "Teachers and bookings"


@case(
    "TB-01",
    M_TB,
    "A pending teacher does not appear in search.",
    "1. Register a teacher and complete the profile (status Pending).\n"
    "2. Search tutors for the teacher's name.\n3. Open the teacher's public profile.",
    "Search returns no result and the profile returns 404 until an admin approves.",
)
def tb01(ctx: Ctx):
    t = ctx.teacher("pending", approve=False)
    found = ctx.anon.call("GET", "/teachers", params={"q": t.name}).json()["total"]
    profile = ctx.anon.call("GET", f"/teachers/{t.profile_id}")
    check(found == 0 and profile.status_code == 404, f"Search found {found}; profile {short(profile)}")
    return f"Search returned 0 results; profile returned {short(profile)}.", f"teacher profile id {t.profile_id}"


@case(
    "TB-02",
    M_TB,
    "An approved teacher is visible and can be booked.",
    "1. Admin approves a pending teacher.\n2. Search tutors for the teacher.\n3. A student books the teacher.",
    "The teacher appears in search and the booking is created as Pending.",
)
def tb02(ctx: Ctx):
    t = ctx.teacher("visible", approve=False)
    need(ctx.admin.call("POST", f"/admin/teachers/{t.profile_id}/approve"), 200, "approve")
    found = ctx.anon.call("GET", "/teachers", params={"q": t.name, "subject": "Maths"}).json()["total"]
    s = ctx.student("booker")
    booking = ctx.book(s, t, accept=False)
    check(found == 1 and booking["status"] == "pending", f"Search found {found}; booking {booking['status']}")
    return "Teacher found in search (1 result); booking created with status pending.", f"booking id {booking['id']}"


@case(
    "TB-03",
    M_TB,
    "A rejected teacher sees the reason and can resubmit.",
    "1. Admin rejects a pending teacher with a reason.\n2. The teacher opens their profile.\n"
    "3. The teacher edits and saves the profile.",
    "The teacher sees status Rejected with the reason; after editing, the status returns to Pending.",
)
def tb03(ctx: Ctx):
    t = ctx.teacher("rejected", approve=False)
    reason = "Please upload your degree certificate."
    need(ctx.admin.call("POST", f"/admin/teachers/{t.profile_id}/reject", json={"reason": reason}), 200, "reject")
    own = t.call("GET", "/teachers/me/profile").json()
    resubmitted = need(t.call("PUT", "/teachers/me/profile", json=PROFILE), 200, "resubmit").json()
    check(
        own["status"] == "rejected" and own["admin_note"] == reason and resubmitted["status"] == "pending",
        f"Status {own['status']}, note {own['admin_note']!r}, after edit {resubmitted['status']}",
    )
    return f"Teacher saw 'rejected' with reason \"{reason}\"; after editing the status was 'pending'.", ""


@case(
    "TB-04",
    M_TB,
    "A duplicate active booking is blocked.",
    "1. A student has an active booking with a teacher.\n2. The student books the same teacher again.",
    "The second booking is refused (HTTP 409, duplicate_booking).",
)
def tb04(ctx: Ctx):
    t, s = ctx.teacher("dup"), ctx.student("dup")
    ctx.book(s, t, accept=False)
    second = s.call(
        "POST",
        "/bookings",
        json={
            "teacher_id": t.profile_id,
            "subject": "Maths",
            "class_level": "Class 10",
            "mode": "online",
            "preferred_days": ["mon"],
            "preferred_time": "5 PM",
            "start_date": (datetime.now(IST).date() + timedelta(days=2)).isoformat(),
        },
    )
    code = second.json().get("error", {}).get("code")
    check(second.status_code == 409 and code == "duplicate_booking", f"Second booking: {short(second)}")
    return f"Second booking refused: {short(second)}, code duplicate_booking.", ""


@case(
    "TB-05",
    M_TB,
    "Contact details stay hidden until the booking is accepted.",
    "1. A student books a teacher (Pending).\n2. Both sides view the booking.\n"
    "3. The teacher accepts.\n4. Both sides view the booking again.",
    "No contact details while Pending; after acceptance each side sees the other's email and phone.",
)
def tb05(ctx: Ctx):
    t, s = ctx.teacher("contact"), ctx.student("contact")
    booking = ctx.book(s, t, accept=False)
    before_s = s.call("GET", f"/bookings/{booking['id']}").json()["contact"]
    before_t = t.call("GET", f"/bookings/{booking['id']}").json()["contact"]
    need(t.call("POST", f"/bookings/{booking['id']}/accept", json={"note": None, "fee_plan": "monthly"}), 200, "accept")
    after_s = s.call("GET", f"/bookings/{booking['id']}").json()["contact"]
    after_t = t.call("GET", f"/bookings/{booking['id']}").json()["contact"]
    check(before_s is None and before_t is None, f"Contact visible while pending: {before_s or before_t}")
    check(
        after_s and after_s["email"] == t.user["email"] and after_t and after_t["email"] == s.user["email"],
        f"After acceptance student saw {after_s}, teacher saw {after_t}",
    )
    return (
        "Pending: contact null for both. Accepted: student saw the teacher's email and phone, "
        "teacher saw the student's."
    ), f"booking id {booking['id']}"


@case(
    "TB-06",
    M_TB,
    "A review is allowed only once, and only after Completed.",
    "1. Student tries to review an Accepted booking.\n2. Teacher marks it Completed.\n"
    "3. Student reviews.\n4. Student reviews again.",
    "Review refused before completion; accepted once after; the second review is refused.",
)
def tb06(ctx: Ctx):
    t, s = ctx.teacher("review"), ctx.student("review")
    booking = ctx.book(s, t)
    body = {"booking_id": booking["id"], "rating": 5, "comment": "Great teacher (QA)"}
    early = s.call("POST", "/reviews", json=body)
    need(t.call("POST", f"/bookings/{booking['id']}/complete"), 200, "complete")
    first = s.call("POST", "/reviews", json=body)
    second = s.call("POST", "/reviews", json=body)
    check(
        early.status_code == 400 and first.status_code == 201 and second.status_code == 409,
        f"Before completion {short(early)}; first {short(first)}; second {short(second)}",
    )
    return f"Before completion {short(early)}; after completion {short(first)}; again {short(second)}.", ""


@case(
    "TB-07",
    M_TB,
    "Blocked or suspended users cannot log in.",
    "1. Admin blocks a student; the student logs in.\n2. Admin suspends a teacher; the teacher logs in.\n"
    "3. Admin unblocks / reinstates; both log in again.",
    "Logins are refused (HTTP 403) while blocked or suspended and work again afterwards.",
)
def tb07(ctx: Ctx):
    s, t = ctx.student("blocked"), ctx.teacher("suspended")
    login = lambda actor: Actor(ctx.web, "login").call(  # noqa: E731
        "POST", "/auth/login", json={"email": actor.user["email"], "password": PASSWORD}
    )
    need(ctx.admin.call("POST", f"/admin/students/{s.id}/block"), 200, "block")
    need(
        ctx.admin.call("POST", f"/admin/teachers/{t.profile_id}/suspend", json={"reason": "QA suspension"}),
        200,
        "suspend",
    )
    blocked, suspended = login(s), login(t)
    need(ctx.admin.call("POST", f"/admin/students/{s.id}/unblock"), 200, "unblock")
    need(ctx.admin.call("POST", f"/admin/teachers/{t.profile_id}/reinstate"), 200, "reinstate")
    s_again, t_again = login(s), login(t)
    check(
        blocked.status_code == 403
        and suspended.status_code == 403
        and s_again.status_code == 200
        and t_again.status_code == 200,
        f"Blocked {short(blocked)}, suspended {short(suspended)}, "
        f"after unblock {short(s_again)}, after reinstate {short(t_again)}",
    )
    return (
        f"Blocked student: {short(blocked)}. Suspended teacher: {short(suspended)}. "
        "Both logged in (HTTP 200) after unblock / reinstate."
    ), ""


@case(
    "TB-08",
    M_TB,
    "Role pages cannot be opened by typing their URL directly.",
    "1. A student types /admin and /teacher in the address bar.\n2. A visitor types /admin/teachers.\n"
    "3. The student calls the admin API directly; a visitor calls it with no login.",
    "Pages redirect to the user's own area or to login; the API answers 403 / 401.",
)
def tb08(ctx: Ctx):
    s = ctx.student("roles")
    admin_page, teacher_page = s.page("/admin"), s.page("/teacher")
    visitor_page = ctx.anon.page("/admin/teachers")
    api_student = s.call("GET", "/admin/dashboard")
    api_visitor = Actor(ctx.web, "anon").call("GET", "/admin/dashboard")
    ok_pages = (
        admin_page.status_code in (307, 308)
        and admin_page.headers.get("location", "").endswith("/student")
        and teacher_page.headers.get("location", "").endswith("/student")
        and "/login" in visitor_page.headers.get("location", "")
    )
    check(
        ok_pages and api_student.status_code == 403 and api_visitor.status_code == 401,
        f"/admin -> {admin_page.status_code} {admin_page.headers.get('location')}; visitor -> "
        f"{visitor_page.headers.get('location')}; API student {short(api_student)}, visitor {short(api_visitor)}",
    )
    return (
        f"Student /admin and /teacher redirected to /student; visitor redirected to "
        f"{visitor_page.headers.get('location')}; API: student {short(api_student)}, visitor "
        f"{short(api_visitor)}."
    ), ""


# ---------------------------------------------------------------- exams

M_EX = "Online exams"


@case(
    "EX-01",
    M_EX,
    "A student without a booking cannot access the teacher's tests.",
    "1. A teacher publishes a test to all their students.\n2. A student with no booking opens it and tries to start it.\n"
    "3. The teacher tries to assign the test to that student.",
    "The student cannot see or start the test; the assignment is refused.",
)
def ex01(ctx: Ctx):
    t, booked, outsider = ctx.teacher("ex-access"), ctx.student("ex-booked"), ctx.student("ex-outsider")
    ctx.book(booked, t)
    exam_id = ctx.exam(t, [ctx.question(t)])
    overview = outsider.call("GET", f"/exams/{exam_id}/overview")
    start = outsider.call("POST", f"/exams/{exam_id}/attempts")
    assign = t.call(
        "POST",
        f"/exams/{exam_id}/assign",
        json={"audience": {"all_students": False, "student_ids": [outsider.id], "batch_ids": []}},
    )
    listed = [
        e["id"]
        for tab in ("upcoming", "available", "completed")
        for e in items(outsider.call("GET", "/exams/mine", params={"tab": tab}).json())
    ]
    check(
        overview.status_code in (403, 404)
        and start.status_code in (403, 404)
        and assign.status_code == 400
        and exam_id not in listed,
        f"Overview {short(overview)}, start {short(start)}, assign {short(assign)}, listed {exam_id in listed}",
    )
    return (
        f"Not listed for the student; overview {short(overview)}; start {short(start)}; assigning them {short(assign)}."
    ), f"test id {exam_id}"


@case(
    "EX-02",
    M_EX,
    "A test cannot be opened outside its time window.",
    "1. A student tries to start a test whose window opens tomorrow.\n"
    "2. The window is moved into the past; the student tries again.",
    "Both attempts are refused.",
)
def ex02(ctx: Ctx):
    t, s = ctx.teacher("ex-window"), ctx.student("ex-window")
    ctx.book(s, t)
    now = utcnow()
    exam_id = ctx.exam(t, [ctx.question(t)], start=now + timedelta(days=1), end=now + timedelta(days=1, hours=2))
    early = s.call("POST", f"/exams/{exam_id}/attempts")
    db_update(Exam, exam_id, starts_at=now - timedelta(hours=3), ends_at=now - timedelta(hours=1))
    late = s.call("POST", f"/exams/{exam_id}/attempts")
    check(
        400 <= early.status_code < 500 and 400 <= late.status_code < 500,
        f"Before window {short(early)}; after window {short(late)}",
    )
    return f"Before the window: {short(early)}. After the window: {short(late)}.", f"test id {exam_id}"


@case(
    "EX-03",
    M_EX,
    "The timer survives a page refresh, and the test auto-submits at zero.",
    "1. A student starts a 30-minute test.\n2. The page is refreshed (state reloaded) and Start pressed again.\n"
    "3. The deadline passes; the background job runs.",
    "The deadline stays the same and the same attempt resumes; after the deadline the attempt is auto-submitted.",
)
def ex03(ctx: Ctx):
    t, s = ctx.teacher("ex-timer"), ctx.student("ex-timer")
    ctx.book(s, t)
    exam_id = ctx.exam(t, [ctx.question(t)])
    first = need(s.call("POST", f"/exams/{exam_id}/attempts"), 201, "start").json()
    time.sleep(2)
    refreshed = need(s.call("GET", f"/exams/attempts/{first['attempt_id']}"), 200, "reload").json()
    resumed = s.call("POST", f"/exams/{exam_id}/attempts").json()
    check(
        refreshed["deadline_at"] == first["deadline_at"]
        and refreshed["remaining_seconds"] < first["remaining_seconds"]
        and resumed["attempt_id"] == first["attempt_id"],
        f"Deadline {first['deadline_at']} -> {refreshed['deadline_at']}; remaining {first['remaining_seconds']} -> "
        f"{refreshed['remaining_seconds']}; resumed attempt {resumed.get('attempt_id')}",
    )
    db_update(ExamAttempt, first["attempt_id"], deadline_at=utcnow() - timedelta(minutes=1))
    job = run_job("exam-clock")
    result = s.call("GET", f"/exams/attempts/{first['attempt_id']}/result").json()
    # Auto-submitted with reason "time_up"; an all-objective test is then marked at once ("evaluated").
    check(
        job == 0 and result.get("submit_reason") == "time_up" and result["status"] in ("auto_submitted", "evaluated"),
        f"Job exit {job}; attempt status {result.get('status')}, reason {result.get('submit_reason')}",
    )
    return (
        f"After reload the deadline was unchanged ({first['deadline_at']}) and the timer kept counting down "
        f"({first['remaining_seconds']}s -> {refreshed['remaining_seconds']}s); Start resumed attempt "
        f"{first['attempt_id']}. After the deadline the attempt was submitted automatically (reason "
        f"{result.get('submit_reason')}) and marked (status {result['status']})."
    ), ""


@case(
    "EX-04",
    M_EX,
    "Answers are kept after a refresh or a lost connection.",
    "1. A student answers question 1 and marks question 2 for review.\n2. The page is reloaded.",
    "Both saved answers come back from the server.",
)
def ex04(ctx: Ctx):
    t, s = ctx.teacher("ex-save"), ctx.student("ex-save")
    ctx.book(s, t)
    q1, q2 = ctx.question(t), ctx.question(t)
    exam_id = ctx.exam(t, [q1, q2])
    state = need(s.call("POST", f"/exams/{exam_id}/attempts"), 201, "start").json()
    option = ctx.option_id(state, q1, "4")
    need(
        s.call(
            "PUT",
            f"/exams/attempts/{state['attempt_id']}/answers/{q1}",
            json={"selected_option_ids": [option], "text_answer": None, "marked_for_review": False},
        ),
        200,
        "answer",
    )
    need(
        s.call(
            "PUT",
            f"/exams/attempts/{state['attempt_id']}/answers/{q2}",
            json={"selected_option_ids": [], "text_answer": None, "marked_for_review": True},
        ),
        200,
        "mark",
    )
    reloaded = s.call("GET", f"/exams/attempts/{state['attempt_id']}").json()
    answers = {a["question_id"]: a for a in reloaded["answers"]}
    check(
        answers.get(q1, {}).get("selected_option_ids") == [option] and answers.get(q2, {}).get("marked_for_review"),
        f"Reloaded answers: {answers}",
    )
    return "After reload: question 1 answer and question 2 'marked for review' were both restored.", ""


@case(
    "EX-05",
    M_EX,
    "Re-attempts are blocked unless allowed.",
    "1. A student submits a single-attempt test and starts it again.\n"
    "2. A student submits a test that allows 2 attempts and starts it again.",
    "The single-attempt test refuses a second start; the 2-attempt test allows attempt 2.",
)
def ex05(ctx: Ctx):
    t, s = ctx.teacher("ex-retry"), ctx.student("ex-retry")
    ctx.book(s, t)
    once = ctx.exam(t, [ctx.question(t)], attempts=1, title="QA one attempt")
    twice = ctx.exam(t, [ctx.question(t)], attempts=2, title="QA two attempts")
    for exam_id in (once, twice):
        state = need(s.call("POST", f"/exams/{exam_id}/attempts"), 201, "start").json()
        need(s.call("POST", f"/exams/attempts/{state['attempt_id']}/submit"), 200, "submit")
    again_once = s.call("POST", f"/exams/{once}/attempts")
    again_twice = s.call("POST", f"/exams/{twice}/attempts")
    check(
        400 <= again_once.status_code < 500
        and again_twice.status_code == 201
        and again_twice.json()["attempt_number"] == 2,
        f"Single-attempt retry {short(again_once)}; two-attempt retry {short(again_twice)}",
    )
    return f"Single-attempt test: {short(again_once)}. Two-attempt test: attempt 2 started (HTTP 201).", ""


@case(
    "EX-06",
    M_EX,
    "Negative marking and totals are calculated correctly.",
    "1. Test with 3 questions (2 + 2 + 1 marks) and 0.5 negative marks per wrong answer.\n"
    "2. Student answers one right, one wrong, leaves one blank, and submits.",
    "Score 2 - 0.5 = 1.5 out of 5; 1 correct, 1 wrong, 1 unanswered.",
)
def ex06(ctx: Ctx):
    t, s = ctx.teacher("ex-neg"), ctx.student("ex-neg")
    ctx.book(s, t)
    qa, qb, qc = ctx.question(t, 2), ctx.question(t, 2), ctx.question(t, 1)
    exam_id = ctx.exam(t, [qa, qb, qc], negative="0.5")
    state = need(s.call("POST", f"/exams/{exam_id}/attempts"), 201, "start").json()
    aid = state["attempt_id"]
    for qid, answer in ((qa, "4"), (qb, "5")):
        need(
            s.call(
                "PUT",
                f"/exams/attempts/{aid}/answers/{qid}",
                json={
                    "selected_option_ids": [ctx.option_id(state, qid, answer)],
                    "text_answer": None,
                    "marked_for_review": False,
                },
            ),
            200,
            "answer",
        )
    need(s.call("POST", f"/exams/attempts/{aid}/submit"), 200, "submit")
    r = s.call("GET", f"/exams/attempts/{aid}/result").json()
    got = (float(r["score"]), float(r["total_marks"]), r["correct_count"], r["wrong_count"], r["unanswered_count"])
    check(got == (1.5, 5.0, 1, 1, 1), f"Score/total/correct/wrong/unanswered = {got}")
    return (
        f"Score {r['score']} of {r['total_marks']}; correct 1, wrong 1, unanswered 1; percentage {r['percentage']}.",
        "",
    )


@case(
    "EX-07",
    M_EX,
    "Correct answers are never sent to the student's browser before submission.",
    "1. A student opens the test's instructions page and starts the test.\n"
    "2. Inspect every response the browser received.",
    "No response contains the correct option flags, accepted answers or explanations.",
)
def ex07(ctx: Ctx):
    t, s = ctx.teacher("ex-leak"), ctx.student("ex-leak")
    ctx.book(s, t)
    exam_id = ctx.exam(t, [ctx.question(t), ctx.question(t, 1)])
    overview = s.call("GET", f"/exams/{exam_id}/overview").text
    state = s.call("POST", f"/exams/{exam_id}/attempts")
    reloaded = s.call("GET", f"/exams/attempts/{state.json()['attempt_id']}").text
    payloads = overview + state.text + reloaded
    leaks = [w for w in ("is_correct", "accepted_answers", "QA explanation text") if w in payloads]
    check(not leaks, f"Found in student payloads: {leaks}")
    return "Overview, start and reload responses contain no answer flags, accepted answers or explanations.", (
        f"{len(payloads)} bytes inspected"
    )


@case(
    "EX-08",
    M_EX,
    "Bulk upload rejects invalid rows and shows clear errors.",
    "1. Upload a CSV with one valid row and two invalid rows (unknown type; missing correct answer).\n"
    "2. Read the preview.",
    "The preview accepts the valid row and lists a clear error for each invalid row.",
)
def ex08(ctx: Ctx):
    t = ctx.teacher("ex-bulk")
    rows = [
        "Subject,Chapter,Question,Type,Option A,Option B,Option C,Option D,Correct Answer,Marks,Explanation",
        "Maths,Algebra,What is 2 + 3?,MCQ,4,5,6,7,B,2,2 + 3 = 5",
        "Maths,Algebra,What is 3 + 3?,Essay,6,7,,,A,2,",
        "Maths,Algebra,What is 4 + 4?,MCQ,8,9,,,,2,",
    ]
    r = need(
        t.call(
            "POST", "/questions/bulk/preview", files={"file": ("questions.csv", "\n".join(rows).encode(), "text/csv")}
        ),
        200,
        "preview",
    ).json()
    errors = {row["row"]: row["errors"] for row in r["rows"] if row["errors"]}
    check(r["valid"] == 1 and r["invalid"] == 2, f"valid {r['valid']}, invalid {r['invalid']}, errors {errors}")
    details = "; ".join(f"row {k}: {', '.join(v)}" for k, v in errors.items())
    return f"1 valid row, 2 rejected. {details}", ""


@case(
    "EX-09",
    M_EX,
    "Results stay hidden until published, when the test is set that way.",
    "1. Test set to 'results after the teacher publishes'; a student submits.\n2. Student opens the result.\n"
    "3. Teacher tries to publish while the test is open.\n4. The test closes; the teacher publishes.",
    "Result hidden before publishing; publishing waits for the test to close; then the result is visible.",
)
def ex09(ctx: Ctx):
    t, s = ctx.teacher("ex-publish"), ctx.student("ex-publish")
    ctx.book(s, t)
    exam_id = ctx.exam(t, [ctx.question(t)], release="on_publish")
    state = need(s.call("POST", f"/exams/{exam_id}/attempts"), 201, "start").json()
    need(s.call("POST", f"/exams/attempts/{state['attempt_id']}/submit"), 200, "submit")
    hidden = s.call("GET", f"/exams/attempts/{state['attempt_id']}/result").json()
    too_early = t.call("POST", f"/exams/{exam_id}/publish-results")
    now = utcnow()
    db_update(Exam, exam_id, starts_at=now - timedelta(hours=3), ends_at=now - timedelta(minutes=5))
    run_job("exam-clock")
    published = t.call("POST", f"/exams/{exam_id}/publish-results")
    shown = s.call("GET", f"/exams/attempts/{state['attempt_id']}/result").json()
    check(
        hidden["result_visible"] is False
        and hidden.get("score") is None
        and too_early.status_code == 400
        and published.status_code == 200
        and shown["result_visible"] is True,
        f"Before: visible={hidden['result_visible']} score={hidden.get('score')}; early publish "
        f"{short(too_early)}; publish {short(published)}; after: visible={shown['result_visible']}",
    )
    return (
        f"Before publishing: result hidden (score not sent). Publishing while open: {short(too_early)}. "
        f"After closing and publishing: result visible, score {shown['score']}."
    ), ""


# ---------------------------------------------------------------- online classes

M_OC = "Online classes"


@case(
    "OC-01",
    M_OC,
    "Only invited students can see the class link.",
    "1. A teacher with two students invites only one to a class.\n2. The other student lists, opens and joins it.\n"
    "3. The invited student joins.",
    "The uninvited student cannot see or join the class; the invited student gets the link.",
)
def oc01(ctx: Ctx):
    t, invited, other = ctx.teacher("oc-link"), ctx.student("oc-invited"), ctx.student("oc-other")
    ctx.book(invited, t)
    ctx.book(other, t)
    class_id = ctx.class_id(
        need(ctx.schedule(t, utcnow() + timedelta(minutes=5), students=(invited,)), (200, 201), "class")
    )
    listed = class_id in [c["id"] for c in items(other.call("GET", "/classes", params={"view": "all"}).json())]
    detail, join_other = other.call("GET", f"/classes/{class_id}"), other.call("POST", f"/classes/{class_id}/join")
    join_invited = invited.call("POST", f"/classes/{class_id}/join")
    check(
        not listed
        and detail.status_code == 404
        and join_other.status_code in (403, 404)
        and join_invited.status_code == 200
        and "zoom.us" in join_invited.text,
        f"Listed {listed}; detail {short(detail)}; other join {short(join_other)}; invited join {short(join_invited)}",
    )
    return (
        f"Uninvited student: not listed, detail {short(detail)}, join {short(join_other)}. "
        "Invited student received the Zoom link."
    ), f"class id {class_id}"


@case(
    "OC-02",
    M_OC,
    "The Join button activates only 10 minutes before class.",
    "1. Student tries to join a class starting in 30 minutes.\n2. Student joins a class starting in 5 minutes.",
    "The first is refused (join not open yet); the second succeeds.",
)
def oc02(ctx: Ctx):
    t, s = ctx.teacher("oc-join"), ctx.student("oc-join")
    ctx.book(s, t)
    now = utcnow()
    later = ctx.class_id(need(ctx.schedule(t, now + timedelta(minutes=30), students=(s,)), (200, 201), "class"))
    soon = ctx.class_id(
        need(ctx.schedule(t, now + timedelta(minutes=5), minutes=20, students=(s,)), (200, 201), "class")
    )
    too_early, in_window = s.call("POST", f"/classes/{later}/join"), s.call("POST", f"/classes/{soon}/join")
    code = too_early.json().get("error", {}).get("code")
    check(
        too_early.status_code == 400 and code == "join_not_open" and in_window.status_code == 200,
        f"30 minutes before: {short(too_early)} ({code}); 5 minutes before: {short(in_window)}",
    )
    return f"30 minutes before: {short(too_early)}. 5 minutes before: joined (HTTP 200).", ""


@case(
    "OC-03",
    M_OC,
    "Overlapping classes for the same teacher are blocked.",
    "1. Teacher schedules a 30-minute class.\n2. Teacher schedules another class starting 15 minutes into it.",
    "The second class is refused.",
)
def oc03(ctx: Ctx):
    t, s = ctx.teacher("oc-overlap"), ctx.student("oc-overlap")
    ctx.book(s, t)
    start = utcnow() + timedelta(hours=3)
    need(ctx.schedule(t, start, students=(s,)), (200, 201), "first class")
    second = ctx.schedule(t, start + timedelta(minutes=15), students=(s,))
    check(second.status_code in (400, 409), f"Overlapping class: {short(second)}")
    return f"Overlapping class refused: {short(second)}.", ""


@case(
    "OC-04",
    M_OC,
    "Invalid or non-Meet/Zoom links are rejected.",
    "1. Schedule classes with an unknown site, a look-alike domain and a plain-http link.\n"
    "2. Schedule with a real Google Meet link.",
    "The three bad links are refused; the Meet link is accepted.",
)
def oc04(ctx: Ctx):
    t, s = ctx.teacher("oc-links"), ctx.student("oc-links")
    ctx.book(s, t)
    start = utcnow() + timedelta(hours=5)
    bad = [
        "https://evil.example.com/meeting",
        "https://meet.google.com.evil.io/abc-defg-hij",
        "http://zoom.us/j/123456789",
    ]
    results = {url: ctx.schedule(t, start, students=(s,), url=url).status_code for url in bad}
    good = ctx.schedule(t, start, students=(s,), url="https://meet.google.com/abc-defg-hij")
    check(
        all(400 <= code < 500 for code in results.values()) and good.status_code in (200, 201),
        f"Bad links {results}; Meet link {short(good)}",
    )
    return f"Refused: {', '.join(f'{u} ({c})' for u, c in results.items())}. Meet link accepted.", ""


# ---------------------------------------------------------------- attendance

M_AT = "Attendance"


@case(
    "AT-01",
    M_AT,
    "Attendance is auto-marked on Join, and late joiners are marked Late.",
    "1. Student joins a class 5 minutes before it starts.\n2. Student joins another class that began 15 minutes ago.",
    "First join recorded Present; the late join recorded Late (later than 10 minutes).",
)
def at01(ctx: Ctx):
    t, s = ctx.teacher("at-auto"), ctx.student("at-auto")
    ctx.book(s, t)
    now = utcnow()
    on_time = ctx.class_id(need(ctx.schedule(t, now + timedelta(minutes=5), students=(s,)), (200, 201), "class"))
    late = ctx.class_id(need(ctx.schedule(t, now + timedelta(hours=2), students=(s,)), (200, 201), "class"))
    db_update(LiveClass, late, starts_at=now - timedelta(minutes=15), ends_at=now + timedelta(minutes=15))
    first, second = s.call("POST", f"/classes/{on_time}/join").json(), s.call("POST", f"/classes/{late}/join").json()
    check(
        first.get("attendance_status") == "present" and second.get("attendance_status") == "late",
        f"On time: {first.get('attendance_status')}; 15 minutes late: {second.get('attendance_status')}",
    )
    return "Joined before start: present. Joined 15 minutes after start: late.", ""


@case(
    "AT-02",
    M_AT,
    "The teacher's 48-hour edit limit works.",
    "1. A class ended 1 hour ago: the teacher changes attendance.\n"
    "2. A class ended 49 hours ago: the teacher changes attendance, then the admin does.",
    "Teacher can edit within 48 hours, not after; the admin can still edit.",
)
def at02(ctx: Ctx):
    t, s = ctx.teacher("at-window"), ctx.student("at-window")
    ctx.book(s, t)
    now = utcnow()
    recent = ctx.class_id(need(ctx.schedule(t, now + timedelta(hours=6), students=(s,)), (200, 201), "class"))
    old = ctx.class_id(need(ctx.schedule(t, now + timedelta(hours=8), students=(s,)), (200, 201), "class"))
    db_update(LiveClass, recent, starts_at=now - timedelta(minutes=90), ends_at=now - timedelta(minutes=60))
    db_update(LiveClass, old, starts_at=now - timedelta(hours=49, minutes=30), ends_at=now - timedelta(hours=49))
    run_job("class-status")
    mark = {"entries": [{"student_id": s.id, "status": "present"}]}
    teacher_recent = t.call("PUT", f"/attendance/classes/{recent}", json=mark)
    teacher_old = t.call("PUT", f"/attendance/classes/{old}", json=mark)
    admin_old = ctx.admin.call("PUT", f"/attendance/classes/{old}", json=mark)
    check(
        teacher_recent.status_code == 200 and teacher_old.status_code == 403 and admin_old.status_code == 200,
        f"Teacher 1h after {short(teacher_recent)}; 49h after {short(teacher_old)}; admin {short(admin_old)}",
    )
    return (
        f"1 hour after class: teacher edit saved. 49 hours after: teacher {short(teacher_old)}; "
        "admin edit saved (HTTP 200)."
    ), ""


@case(
    "AT-03",
    M_AT,
    "Approved leave shows as Excused and does not lower the percentage.",
    "1. Student attends one class.\n2. Student applies for leave for a second class; the teacher approves.\n"
    "3. Both classes finish; the student opens My Attendance.",
    "Second class shows Excused; attendance is 100% (excused classes are not counted).",
)
def at03(ctx: Ctx):
    t, s = ctx.teacher("at-leave"), ctx.student("at-leave")
    ctx.book(s, t)
    now = utcnow()
    attended = ctx.class_id(need(ctx.schedule(t, now + timedelta(minutes=5), students=(s,)), (200, 201), "class"))
    skipped = ctx.class_id(need(ctx.schedule(t, now + timedelta(hours=10), students=(s,)), (200, 201), "class"))
    need(s.call("POST", f"/classes/{attended}/join"), 200, "join")
    leave = need(
        s.call(
            "POST",
            "/leave-requests",
            json={"class_id": skipped, "teacher_id": None, "leave_date": None, "reason": "Family function (QA)"},
        ),
        (200, 201),
        "apply leave",
    ).json()
    need(t.call("POST", f"/leave-requests/{leave['id']}/approve", json={"note": "Approved"}), 200, "approve leave")
    db_update(LiveClass, attended, starts_at=now - timedelta(hours=3), ends_at=now - timedelta(hours=2))
    db_update(LiveClass, skipped, starts_at=now - timedelta(hours=2), ends_at=now - timedelta(hours=1))
    run_job("class-status")
    sheet = t.call("GET", f"/attendance/classes/{skipped}").json()
    status = next((e["status"] for e in sheet["entries"] if e["student_id"] == s.id), None)
    overall = s.call("GET", "/attendance/me").json()["overall"]
    check(
        status == "excused" and float(overall["percent"]) == 100.0 and overall["excused"] == 1,
        f"Leave class status {status}; summary {overall}",
    )
    return (
        f"Leave class recorded 'excused'. Summary: held {overall['held']}, present {overall['present']}, "
        f"excused {overall['excused']}, attendance {overall['percent']}%."
    ), ""


# ---------------------------------------------------------------- fees

M_FE = "Fees and payments"


def _fee_setup(ctx: Ctx) -> tuple[Actor, Actor, Actor]:
    if "fee" not in ctx.ids:
        t, s1, s2 = ctx.teacher("fee"), ctx.student("fee-1"), ctx.student("fee-2")
        ctx.book(s1, t)
        ctx.book(s2, t)
        if run_job("fee-dues") != 0:
            raise SetupError("fee-dues job failed")
        ctx.ids["fee"] = (t, s1, s2)
    return ctx.ids["fee"]


def _due(student: Actor) -> dict:
    dues = items(student.call("GET", "/fees/dues").json())
    if not dues:
        raise SetupError("no fee due was created for the student")
    return dues[0]


@case(
    "FE-01",
    M_FE,
    "A payment is marked Paid only after the server verifies it with the gateway.",
    "1. Student clicks Pay Now (gateway order created).\n2. The browser reports success with a forged signature.\n"
    "3. The browser reports success with the gateway's real signature.",
    "The fee stays unpaid until a correctly signed confirmation is verified on the server.",
)
def fe01(ctx: Ctx):
    _, s, _ = _fee_setup(ctx)
    due = _due(s)
    order = need(s.call("POST", f"/fees/dues/{due['id']}/pay"), (200, 201), "pay").json()
    after_order = _due(s)["status"]
    forged = s.call(
        "POST",
        "/fees/payments/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": "pay_fake_qa_forged",
            "razorpay_signature": "forged-signature",
        },
    )
    after_forged = _due(s)["status"]
    genuine = s.call(
        "POST",
        "/fees/payments/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": f"pay_fake_qa{RUN}a",
            "razorpay_signature": "fake-signature",
        },
    )
    after = _due(s)["status"]
    ctx.ids["payment"] = order["payment_id"]
    check(
        after_order != "paid"
        and 400 <= forged.status_code < 500
        and after_forged != "paid"
        and genuine.status_code == 200
        and after == "paid",
        f"After order {after_order}; forged {short(forged)} -> {after_forged}; genuine {short(genuine)} -> {after}",
    )
    return (
        f"After Pay Now: '{after_order}'. Forged signature: {short(forged)}, still '{after_forged}'. "
        f"Verified signature: '{after}'."
    ), f"payment id {order['payment_id']}, amount {due['total']}"


@case(
    "FE-02",
    M_FE,
    "A failed payment can be retried, and the same period cannot be paid twice.",
    "1. Student's payment fails at the gateway.\n2. Student pays again successfully.\n3. Student tries to pay the same month again.",
    "The failed attempt is recorded; the retry succeeds; a second payment for the period is refused.",
)
def fe02(ctx: Ctx):
    _, _, s = _fee_setup(ctx)
    due = _due(s)
    first = need(s.call("POST", f"/fees/dues/{due['id']}/pay"), (200, 201), "pay").json()
    failed = s.call("POST", f"/fees/payments/{first['payment_id']}/failed", json={"reason": "Card declined (QA)"})
    retry = need(s.call("POST", f"/fees/dues/{due['id']}/pay"), (200, 201), "retry").json()
    verified = s.call(
        "POST",
        "/fees/payments/verify",
        json={
            "razorpay_order_id": retry["order_id"],
            "razorpay_payment_id": f"pay_fake_qa{RUN}b",
            "razorpay_signature": "fake-signature",
        },
    )
    again = s.call("POST", f"/fees/dues/{due['id']}/pay")
    statuses = {p["id"]: p["status"] for p in items(s.call("GET", "/fees/payments").json())}
    check(
        failed.status_code == 200
        and statuses.get(first["payment_id"]) == "failed"
        and verified.status_code == 200
        and retry["payment_id"] != first["payment_id"]
        and again.status_code in (400, 409),
        f"Failure {short(failed)} -> {statuses.get(first['payment_id'])}; retry {short(verified)}; "
        f"pay again {short(again)}",
    )
    return (
        f"First attempt recorded as 'failed'; retry (new payment {retry['payment_id']}) paid; "
        f"paying the same month again: {short(again)}."
    ), ""


@case(
    "FE-03",
    M_FE,
    "Receipt and transaction records match the gateway records.",
    "1. Open the paid payment in Payment History.\n2. Download its PDF receipt.",
    "The record holds the gateway's payment ID and the amount; the receipt shows the same receipt number, "
    "transaction ID and amount.",
)
def fe03(ctx: Ctx):
    _, s, _ = _fee_setup(ctx)
    payment_id = ctx.ids.get("payment")
    if payment_id is None:
        raise SetupError("FE-01 did not create a payment")
    record = next(p for p in items(s.call("GET", "/fees/payments").json()) if p["id"] == payment_id)
    receipt = s.call("GET", f"/fees/payments/{payment_id}/receipt")
    content = pdf_text(receipt.content)
    # Receipts print "Rs. 2,500" (Indian grouping; paise only when not zero): compare as numbers.
    printed = [float(a.replace(",", "")) for a in re.findall(r"Rs\.\s*([\d,]+(?:\.\d+)?)", content)]
    found = {
        "receipt number": record["receipt_number"] in content,
        "transaction ID": record["gateway_payment_id"] in content,
        "amount": float(record["amount"]) in printed,
    }
    check(
        receipt.status_code == 200
        and receipt.content.startswith(b"%PDF")
        and record["gateway_payment_id"] == f"pay_fake_qa{RUN}a"
        and all(found.values()),
        f"Receipt {short(receipt)}; record gateway id {record['gateway_payment_id']}; found in PDF {found}",
    )
    return (
        f"Record: receipt {record['receipt_number']}, gateway ID {record['gateway_payment_id']}, amount "
        f"{record['amount']}. The PDF receipt shows the same three values."
    ), f"payment id {payment_id}"


@case(
    "FE-04",
    M_FE,
    "Commission and teacher payout amounts are calculated correctly.",
    "1. Two students each pay ₹2,500 with a 10% commission.\n2. Teacher adds bank details; admin verifies them.\n"
    "3. Admin creates the payout and marks it paid.",
    "Earnings: ₹5,000 collected, ₹500 commission, ₹4,500 net; payout ₹4,500 net, then shown as paid out.",
)
def fe04(ctx: Ctx):
    t, _, _ = _fee_setup(ctx)
    earnings = t.call("GET", "/fees/earnings").json()
    need(
        t.call(
            "PUT",
            "/fees/bank-details",
            json={"account_holder": t.name, "account_number": "123456789012", "ifsc": "SBIN0001234", "upi_id": None},
        ),
        200,
        "bank details",
    )
    bank = next(
        b
        for b in items(ctx.admin.call("GET", "/admin/finance/bank-details").json())
        if b.get("teacher_id") == t.profile_id
    )
    need(ctx.admin.call("POST", f"/admin/finance/bank-details/{bank['id']}/verify"), 200, "verify bank")
    payout = need(
        ctx.admin.call("POST", "/admin/finance/payouts", json={"teacher_id": t.profile_id, "note": "QA"}),
        (200, 201),
        "create payout",
    ).json()
    paid = need(
        ctx.admin.call("POST", f"/admin/finance/payouts/{payout['id']}/mark-paid", json={"reference": f"UTR-QA-{RUN}"}),
        200,
        "mark paid",
    ).json()
    after = t.call("GET", "/fees/earnings").json()
    got = (
        float(earnings["gross_collected"]),
        float(earnings["commission"]),
        float(earnings["net_earnings"]),
        float(payout["gross_amount"]),
        float(payout["commission_amount"]),
        float(payout["net_amount"]),
        paid["status"],
        float(after["paid_out"]),
    )
    check(got == (5000.0, 500.0, 4500.0, 5000.0, 500.0, 4500.0, "paid", 4500.0), f"Got {got}")
    return (
        f"Earnings: collected {earnings['gross_collected']}, commission {earnings['commission']} "
        f"({earnings['commission_rate']}%), net {earnings['net_earnings']}. Payout: gross {payout['gross_amount']}, "
        f"commission {payout['commission_amount']}, net {payout['net_amount']}, status {paid['status']}; "
        f"teacher's paid-out total {after['paid_out']}."
    ), f"payout id {payout['id']}"


# ---------------------------------------------------------------- certificates

M_CE = "Certificates"


def _cert_setup(ctx: Ctx) -> tuple[Actor, list[tuple[Actor, dict, dict]]]:
    if "cert" not in ctx.ids:
        t = ctx.teacher("cert")
        issued = []
        for tag in ("cert-1", "cert-2"):
            s = ctx.student(tag)
            booking = ctx.book(s, t)
            need(t.call("POST", f"/bookings/{booking['id']}/complete"), 200, "complete")
            certs = items(s.call("GET", "/certificates/mine").json())
            if not certs:
                raise SetupError("no certificate was issued on completion")
            issued.append((s, booking, certs[0]))
        ctx.ids["cert"] = (t, issued)
    return ctx.ids["cert"]


@case(
    "CE-01",
    M_CE,
    "The certificate number is unique and the QR code opens the correct verification page.",
    "1. Two students complete their tuition (certificates issued automatically).\n"
    "2. Compare the numbers; download a PDF; open its verification link.",
    "Numbers differ; the PDF's QR/verification link is <site>/verify-certificate/<number> and that page "
    "shows the right student.",
)
def ce01(ctx: Ctx):
    _, issued = _cert_setup(ctx)
    (s1, _, c1), (_, _, c2) = issued
    pdf = s1.call("GET", f"/certificates/{c1['id']}/pdf")
    url = f"{settings.public_app_url}/verify-certificate/{c1['number']}"
    in_pdf = url in pdf_text(pdf.content)
    page = ctx.anon.page(f"/verify-certificate/{c1['number']}")
    check(
        c1["number"] != c2["number"]
        and re.fullmatch(r"[A-Z]+-\d{4}-\d{6}", c1["number"])
        and in_pdf
        and page.status_code == 200
        and s1.name in page.text,
        f"Numbers {c1['number']} / {c2['number']}; URL in PDF {in_pdf}; page {page.status_code}",
    )
    return (
        f"Numbers {c1['number']} and {c2['number']} differ. The PDF links to {url}; that page shows '{s1.name}'."
    ), ""


@case(
    "CE-02",
    M_CE,
    "A revoked certificate shows as Revoked on the verification page.",
    "1. Admin revokes a certificate with a reason.\n2. Anyone opens its verification page.",
    "The verification result and page say Revoked.",
)
def ce02(ctx: Ctx):
    _, issued = _cert_setup(ctx)
    _, _, cert = issued[1]
    need(
        ctx.admin.call("POST", f"/admin/certificates/{cert['id']}/revoke", json={"reason": "Issued by mistake (QA)"}),
        200,
        "revoke",
    )
    result = ctx.anon.call("GET", f"/certificates/verify/{cert['number']}").json()
    page = ctx.anon.page(f"/verify-certificate/{cert['number']}")
    check(
        result["status"] == "revoked" and result["valid"] is False and "Revoked" in page.text,
        f"Verification {result}; 'Revoked' on page {'Revoked' in page.text}",
    )
    return f"Verification for {cert['number']}: status revoked, valid false; the page shows 'Revoked'.", ""


@case(
    "CE-03",
    M_CE,
    "Duplicate certificates are not issued for the same course or test.",
    "1. A student already has a Course Completion certificate for a booking.\n"
    "2. The teacher issues it again by hand for the same booking.",
    "The duplicate is refused and the student still has one certificate.",
)
def ce03(ctx: Ctx):
    t, issued = _cert_setup(ctx)
    s, booking, cert = issued[0]
    duplicate = t.call(
        "POST",
        "/certificates",
        json={
            "student_id": s.id,
            "type": "course_completion",
            "title": cert["title"],
            "booking_id": booking["id"],
            "exam_id": None,
            "score_text": None,
            "grade": None,
            "rank": None,
            "period_start": None,
            "period_end": None,
        },
    )
    count = len(items(s.call("GET", "/certificates/mine").json()))
    check(duplicate.status_code == 409 and count == 1, f"Duplicate {short(duplicate)}; certificates {count}")
    return f"Duplicate refused: {short(duplicate)}. The student still has 1 certificate.", ""


# ---------------------------------------------------------------- general

M_GE = "General"


@case(
    "GE-01",
    M_GE,
    "Every page opens for its role.",
    "Open every student, teacher, admin and public page as the matching user.",
    "Every page loads (HTTP 200) without an error screen.",
)
def ge01(ctx: Ctx):
    t = ctx.teacher("pages")
    s = ctx.student("pages")
    ctx.book(s, t)
    pages = {
        s: [
            "/student",
            "/student/notifications",
            "/student/classes",
            "/student/tests",
            "/student/progress",
            "/student/attendance",
            "/student/certificates",
            "/student/bookings",
            "/student/fees",
            "/student/payments",
            "/tutors",
            f"/tutors/{t.profile_id}",
        ],
        t: [
            "/teacher",
            "/teacher/notifications",
            "/teacher/bookings",
            "/teacher/batches",
            "/teacher/leave-requests",
            "/teacher/classes",
            "/teacher/classes/new",
            "/teacher/attendance",
            "/teacher/tests",
            "/teacher/tests/new",
            "/teacher/question-bank",
            "/teacher/question-bank/upload",
            "/teacher/evaluations",
            "/teacher/certificates",
            "/teacher/earnings",
            "/teacher/bank-details",
            "/teacher/profile",
            "/teacher/integrations",
        ],
        ctx.admin: [
            "/admin",
            "/admin/settings",
            "/admin/teachers",
            "/admin/students",
            "/admin/bookings",
            "/admin/classes",
            "/admin/attendance",
            "/admin/tests",
            "/admin/certificates",
            "/admin/certificate-templates",
            "/admin/finance",
            "/admin/payments",
            "/admin/refunds",
            "/admin/payouts",
        ],
        ctx.anon: [
            "/",
            "/tutors",
            "/login",
            "/register",
            "/become-a-tutor",
            "/verify-certificate",
            "/privacy",
            "/terms",
        ],
    }
    failures, total = [], 0
    for actor, paths in pages.items():
        for path in paths:
            total += 1
            r = actor.page(path)
            if r.status_code != 200 or "Something went wrong" in r.text:
                failures.append(f"{path} ({r.status_code})")
    check(not failures, f"{len(failures)} of {total} pages failed: {', '.join(failures)}")
    return f"All {total} pages loaded (HTTP 200).", ""


@case(
    "GE-02",
    M_GE,
    "Background jobs run without errors.",
    "Run every scheduled job once (message delivery, reminders, test clock, class status, attendance alerts, fee dues).",
    "Every job finishes successfully.",
)
def ge02(ctx: Ctx):
    code = run_job()
    check(code == 0, f"Job runner exit code {code}")
    return "All 8 background jobs ran once and finished successfully.", ""


# ---------------------------------------------------------------- runner and report


def environment(web: str) -> dict[str, str]:
    with SessionLocal() as db:
        db_version = db.execute(text("SELECT VERSION()")).scalar()
    package = ROOT / "frontend" / "node_modules" / "next" / "package.json"
    next_version = re.search(r'"version":\s*"([^"]+)"', package.read_text()).group(1) if package.exists() else "?"
    return {
        "Run date": datetime.now(IST).strftime("%d %b %Y, %H:%M IST"),
        "Web app under test": web,
        "Database server": f"{db_version} (throwaway test database)",
        "Frameworks": f"FastAPI backend, Next.js {next_version} frontend",
        "Payment gateway": "fake (development gateway; no money moves)",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="TutorNest system test")
    parser.add_argument("--web", required=True)
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument(
        "--report", default=str(ROOT / "qa" / "reports" / f"TutorNest_Test_Report_{datetime.now():%Y-%m-%d}.xlsx")
    )
    parser.add_argument("--unit-summary", default="")
    parser.add_argument("--frontend-summary", default="")
    args = parser.parse_args()

    admin = Actor(args.web, "admin")
    need(
        admin.call("POST", "/auth/login", json={"email": args.admin_email, "password": args.admin_password}),
        200,
        "admin login",
    )
    ctx = Ctx(web=args.web, admin=admin, anon=Actor(args.web, "visitor"))

    for c in CASES:
        started = time.monotonic()
        try:
            c.actual, c.evidence = c.func(ctx)
            c.status = "Pass"
        except Fail as exc:
            c.status, c.actual, c.evidence = "Fail", exc.actual, exc.evidence
        except Exception as exc:  # noqa: BLE001 - record and continue
            c.status, c.actual = "Fail", f"Error during the test: {exc}"
            c.evidence = traceback.format_exc(limit=2)[-400:]
        c.seconds = time.monotonic() - started
        print(f"{c.status:4}  {c.id}  {c.title}" + ("" if c.status == "Pass" else f"\n      -> {c.actual}"))

    from report import write_report  # noqa: PLC0415 - qa/report.py, next to this file

    meta = environment(args.web)
    meta["Backend automated tests"] = args.unit_summary or "not run"
    meta["Frontend checks"] = args.frontend_summary or "not run"
    path = write_report(CASES, meta, Path(args.report))
    passed = sum(c.status == "Pass" for c in CASES)
    print(f"\n{passed}/{len(CASES)} test cases passed. Report: {path}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
