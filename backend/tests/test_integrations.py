"""Automatic Meet/Zoom links and attendance reports. Every provider call is mocked."""

from collections.abc import Callable, Iterator
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.core.crypto import encrypt_text
from app.modules.classes.models import ClassPlatform
from app.modules.integrations import http as integrations_http
from app.modules.integrations import meetings, zoom
from app.modules.integrations.common import MeetingDetails, MeetingIntegrationError
from app.modules.integrations.models import MeetingAccount, MeetingProvider
from tests.factories import API, PASSWORD, auth, register_teacher

STARTS = datetime(2026, 12, 20, 11, 30)  # naive UTC
Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def provider(monkeypatch) -> Iterator[tuple[dict[tuple[str, str], Handler], list[httpx.Request]]]:
    """Routes every outgoing call to handlers the test registers, keyed by (method, URL)."""
    routes: dict[tuple[str, str], Handler] = {}
    calls: list[httpx.Request] = []

    def dispatch(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        key = (request.method, f"{request.url.scheme}://{request.url.host}{request.url.path}")
        if key not in routes:
            return httpx.Response(599, json={"message": f"unexpected call {key}"})
        return routes[key](request)

    monkeypatch.setattr(integrations_http, "transport", httpx.MockTransport(dispatch))
    zoom.reset_token_cache()
    yield routes, calls
    zoom.reset_token_cache()


@pytest.fixture
def zoom_keys(monkeypatch) -> None:
    monkeypatch.setattr(settings, "zoom_account_id", "acc-1")
    monkeypatch.setattr(settings, "zoom_client_id", "zoom-client")
    monkeypatch.setattr(settings, "zoom_client_secret", "zoom-secret")


@pytest.fixture
def google_keys(monkeypatch) -> None:
    monkeypatch.setattr(settings, "google_client_id", "google-client")
    monkeypatch.setattr(settings, "google_client_secret", "google-secret")


def form(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


def login(client: TestClient, email: str) -> None:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200


def test_status_when_nothing_is_configured(client: TestClient, approved_teacher: dict) -> None:
    teacher = auth(approved_teacher["token"])
    status = client.get(f"{API}/integrations/status", headers=teacher).json()
    assert status["google"] == {"configured": False, "connected": False, "account_email": None}
    assert status["zoom"]["configured"] is False
    assert client.get(f"{API}/integrations/google/connect", headers=teacher).status_code == 400

    saved = client.put(
        f"{API}/integrations/zoom", json={"user_email": "Ravi@Zoom.Example"}, headers=teacher
    ).json()
    assert saved["zoom"]["account_email"] == "ravi@zoom.example"
    cleared = client.put(f"{API}/integrations/zoom", json={"user_email": None}, headers=teacher)
    assert cleared.json()["zoom"]["account_email"] is None


def test_meetings_need_a_configured_provider(db: Session, approved_teacher: dict) -> None:
    for platform in (ClassPlatform.ZOOM, ClassPlatform.GOOGLE_MEET):
        with pytest.raises(MeetingIntegrationError):
            meetings.create_meeting(
                db,
                approved_teacher["id"],
                platform,
                title="Algebra",
                starts_at=STARTS,
                duration_minutes=60,
            )
    with pytest.raises(MeetingIntegrationError):
        meetings.fetch_participants(db, approved_teacher["id"], ClassPlatform.ZOOM, "")


def test_zoom_creates_meetings_and_reads_reports(
    client: TestClient, db: Session, approved_teacher: dict, provider, zoom_keys
) -> None:
    routes, calls = provider
    client.put(
        f"{API}/integrations/zoom",
        json={"user_email": "ravi@zoom.example"},
        headers=auth(approved_teacher["token"]),
    )

    def token(request: httpx.Request) -> httpx.Response:
        assert request.url.params["grant_type"] == "account_credentials"
        assert request.url.params["account_id"] == "acc-1"
        assert request.headers["authorization"].startswith("Basic ")
        return httpx.Response(200, json={"access_token": "zoom-token", "expires_in": 3600})

    def create(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer zoom-token"
        body = request.content.replace(b" ", b"")
        assert b'"start_time":"2026-12-20T11:30:00Z"' in body
        assert b'"duration":60' in body and b'"type":2' in body
        return httpx.Response(
            201,
            json={
                "id": 81234,
                "join_url": "https://us06web.zoom.us/j/81234?pwd=x",
                "password": "abc12",
            },
        )

    pages = {
        "": {
            "next_page_token": "p2",
            "participants": [
                {
                    "name": "Asha Roy",
                    "user_email": "asha@example.com",
                    "join_time": "2026-12-20T11:31:00Z",
                    "duration": 1200,
                },
                {
                    "name": "Ravi Sen",
                    "user_email": "",
                    "join_time": "2026-12-20T11:29:00Z",
                    "duration": 3600,
                },
            ],
        },
        "p2": {
            "next_page_token": "",
            "participants": [
                {
                    "name": "Asha Roy",
                    "user_email": "ASHA@example.com",
                    "join_time": "2026-12-20T11:55:00Z",
                    "duration": 600,
                },
            ],
        },
    }

    def report(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=pages[request.url.params.get("next_page_token", "")])

    routes[("POST", "https://zoom.us/oauth/token")] = token
    routes[("POST", "https://api.zoom.us/v2/users/ravi@zoom.example/meetings")] = create
    routes[("GET", "https://api.zoom.us/v2/report/meetings/81234/participants")] = report

    details = meetings.create_meeting(
        db,
        approved_teacher["id"],
        ClassPlatform.ZOOM,
        title="Algebra",
        starts_at=STARTS,
        duration_minutes=60,
    )
    assert details == MeetingDetails(
        join_url="https://us06web.zoom.us/j/81234?pwd=x",
        meeting_id="81234",
        passcode="abc12",
        provider_ref="81234",
    )

    people = meetings.fetch_participants(
        db, approved_teacher["id"], ClassPlatform.ZOOM, details.provider_ref
    )
    asha = next(p for p in people if p.email == "asha@example.com")
    assert (asha.joined_at, asha.minutes_attended) == (
        datetime(2026, 12, 20, 11, 31),
        30,
    )  # rejoin merged
    assert [p.name for p in people] == ["Ravi Sen", "Asha Roy"]  # sorted by join time
    token_calls = [c for c in calls if c.url.host == "zoom.us"]
    assert len(token_calls) == 1  # the app token is reused


def test_zoom_errors_are_readable(db: Session, approved_teacher: dict, provider, zoom_keys) -> None:
    routes, _ = provider
    routes[("POST", "https://zoom.us/oauth/token")] = lambda r: httpx.Response(
        200, json={"access_token": "t", "expires_in": 3600}
    )
    routes[("POST", "https://api.zoom.us/v2/users/me/meetings")] = lambda r: httpx.Response(
        400, json={"code": 300, "message": "Invalid meeting start time"}
    )
    with pytest.raises(MeetingIntegrationError, match="Invalid meeting start time"):
        meetings.create_meeting(
            db,
            approved_teacher["id"],
            ClassPlatform.ZOOM,
            title="X",
            starts_at=STARTS,
            duration_minutes=30,
        )
    routes[("GET", "https://api.zoom.us/v2/report/meetings/1/participants")] = lambda r: (
        httpx.Response(404, json={"message": "Meeting does not exist"})
    )
    with pytest.raises(MeetingIntegrationError, match="no report"):
        meetings.fetch_participants(db, approved_teacher["id"], ClassPlatform.ZOOM, "1")


def _google_token_route(routes: dict, *, refresh_token: str | None = "g-refresh") -> list[dict]:
    grants: list[dict] = []

    def token(request: httpx.Request) -> httpx.Response:
        data = form(request)
        grants.append(data)
        assert data["client_id"] == "google-client" and data["client_secret"] == "google-secret"
        if data["grant_type"] == "authorization_code":
            body = {
                "access_token": "g-access",
                "expires_in": 3599,
                "id_token": jwt.encode(
                    {"email": "Ravi@Gmail.com"}, "a-fake-google-signing-key-for-tests"
                ),
            }
            if refresh_token:
                body["refresh_token"] = refresh_token
            return httpx.Response(200, json=body)
        if data["refresh_token"] == "revoked":
            return httpx.Response(
                400,
                json={
                    "error": "invalid_grant",
                    "error_description": "Token has been expired or revoked.",
                },
            )
        return httpx.Response(200, json={"access_token": "g-access", "expires_in": 3599})

    routes[("POST", "https://oauth2.googleapis.com/token")] = token
    return grants


def _start_connect(client: TestClient, teacher_token: str) -> str:
    url = client.get(f"{API}/integrations/google/connect", headers=auth(teacher_token)).json()[
        "authorize_url"
    ]
    query = parse_qs(urlparse(url).query)
    assert query["client_id"] == ["google-client"]
    assert query["redirect_uri"] == [
        f"{settings.public_app_url}/api/v1/integrations/google/callback"
    ]
    assert query["access_type"] == ["offline"] and query["prompt"] == ["consent"]
    assert "https://www.googleapis.com/auth/calendar.events" in query["scope"][0]
    return query["state"][0]


def test_google_connect_create_meeting_report_and_disconnect(
    client: TestClient, db: Session, approved_teacher: dict, provider, google_keys
) -> None:
    routes, calls = provider
    grants = _google_token_route(routes)
    state = _start_connect(client, approved_teacher["token"])
    login(client, "teacher@example.com")  # the callback arrives in the teacher's browser

    callback = client.get(
        f"{API}/integrations/google/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    assert (
        callback.headers["location"]
        == f"{settings.public_app_url}/teacher/integrations?google=connected"
    )
    assert grants[0]["code"] == "auth-code" and grants[0]["grant_type"] == "authorization_code"

    status = client.get(
        f"{API}/integrations/status", headers=auth(approved_teacher["token"])
    ).json()
    assert status["google"] == {
        "configured": True,
        "connected": True,
        "account_email": "ravi@gmail.com",
    }
    stored = db.scalars(select(MeetingAccount)).one()
    assert stored.refresh_token_encrypted and "g-refresh" not in stored.refresh_token_encrypted

    def create_event(request: httpx.Request) -> httpx.Response:
        assert request.url.params["conferenceDataVersion"] == "1"
        assert request.headers["authorization"] == "Bearer g-access"
        assert b"hangoutsMeet" in request.content and b"2026-12-20T12:30:00Z" in request.content
        return httpx.Response(
            200,
            json={
                "id": "event-1",
                "hangoutLink": "https://meet.google.com/abc-defg-hij",
                "conferenceData": {"conferenceId": "abc-defg-hij"},
            },
        )

    routes[("POST", "https://www.googleapis.com/calendar/v3/calendars/primary/events")] = (
        create_event
    )
    details = meetings.create_meeting(
        db,
        approved_teacher["id"],
        ClassPlatform.GOOGLE_MEET,
        title="Algebra",
        starts_at=STARTS,
        duration_minutes=60,
    )
    assert details.join_url == "https://meet.google.com/abc-defg-hij"
    assert details.meeting_id == "abc-defg-hij" and details.provider_ref == "abc-defg-hij|event-1"

    def records(request: httpx.Request) -> httpx.Response:
        assert request.url.params["filter"] == 'space.meeting_code = "abc-defg-hij"'
        return httpx.Response(
            200, json={"conferenceRecords": [{"name": "conferenceRecords/rec-1"}]}
        )

    def participants(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "participants": [
                    {
                        "signedinUser": {"user": "users/42", "displayName": "Asha Roy"},
                        "earliestStartTime": "2026-12-20T11:31:00.123456789Z",
                        "latestEndTime": "2026-12-20T12:21:00Z",
                    },
                    {
                        "anonymousUser": {"displayName": "Guest"},
                        "earliestStartTime": "2026-12-20T11:40:00Z",
                        "latestEndTime": "2026-12-20T11:50:00Z",
                    },
                ]
            },
        )

    routes[("GET", "https://meet.googleapis.com/v2/conferenceRecords")] = records
    routes[("GET", "https://meet.googleapis.com/v2/conferenceRecords/rec-1/participants")] = (
        participants
    )
    people = meetings.fetch_participants(
        db, approved_teacher["id"], ClassPlatform.GOOGLE_MEET, details.provider_ref
    )
    assert [(p.name, p.email, p.minutes_attended) for p in people] == [
        ("Asha Roy", None, 50),
        ("Guest", None, 10),
    ]

    revoked: list[str] = []
    routes[("POST", "https://oauth2.googleapis.com/revoke")] = lambda r: (
        revoked.append(r.url.params["token"]) or httpx.Response(200)
    )
    assert (
        client.delete(
            f"{API}/integrations/google", headers=auth(approved_teacher["token"])
        ).status_code
        == 204
    )
    assert revoked == ["g-refresh"]
    after = client.get(f"{API}/integrations/status", headers=auth(approved_teacher["token"])).json()
    assert after["google"]["connected"] is False
    assert all(
        c.url.host != "accounts.google.com" for c in calls
    )  # the consent page is the browser's job


def test_google_callback_refuses_bad_requests(
    client: TestClient, approved_teacher: dict, provider, google_keys
) -> None:
    routes, _ = provider
    url = f"{API}/integrations/google/callback"

    def reason(**params: str) -> str:
        location = client.get(url, params=params, follow_redirects=False).headers["location"]
        return parse_qs(urlparse(location).query).get("reason", ["connected"])[0]

    state = _start_connect(client, approved_teacher["token"])
    assert reason(error="access_denied", state=state) == "denied"
    assert reason(code="c", state="forged") == "expired"

    client.cookies.clear()
    assert reason(code="c", state=state) == "session"  # not logged in
    register_teacher(client, email="other@example.com")  # logged in as someone else
    assert reason(code="c", state=state) == "session"

    login(client, "teacher@example.com")
    _google_token_route(routes, refresh_token=None)
    assert reason(code="c", state=state) == "no_offline"


def test_withdrawn_google_access_asks_to_reconnect(
    db: Session, approved_teacher: dict, provider, google_keys
) -> None:
    routes, _ = provider
    _google_token_route(routes)
    db.add(
        MeetingAccount(
            teacher_profile_id=approved_teacher["id"],
            provider=MeetingProvider.GOOGLE,
            refresh_token_encrypted=encrypt_text("revoked"),
            connected_at=utcnow(),
        )
    )
    db.commit()
    with pytest.raises(MeetingIntegrationError, match="Connect your Google account again"):
        meetings.create_meeting(
            db,
            approved_teacher["id"],
            ClassPlatform.GOOGLE_MEET,
            title="X",
            starts_at=STARTS,
            duration_minutes=30,
        )
