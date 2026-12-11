"""Zoom through a Server-to-Server OAuth app on the platform's Zoom account.

Setup (Zoom App Marketplace > Develop > Build app > Server-to-Server OAuth):
- scopes: meeting:write:meeting:admin (create meetings) and
  report:read:list_meeting_participants:admin (attendance reports; needs a paid Zoom plan);
- put the Account ID, Client ID and Client secret in ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID and
  ZOOM_CLIENT_SECRET.
Meetings are hosted by the teacher's Zoom user when they saved their Zoom email (they must be
a user on the platform's Zoom account), otherwise by the app's owner ("me").
"""

import time
from datetime import datetime
from urllib.parse import quote

from app.core.config import settings
from app.modules.integrations import http
from app.modules.integrations.common import (
    MeetingDetails,
    MeetingIntegrationError,
    Participant,
    merge_participant,
    parse_time,
    to_participants,
    utc_iso,
)

TOKEN_URL = "https://zoom.us/oauth/token"
API = "https://api.zoom.us/v2"

_token: tuple[str, float] | None = None  # (access token, monotonic expiry)


def configured() -> bool:
    return bool(
        settings.zoom_account_id and settings.zoom_client_id and settings.zoom_client_secret
    )


def reset_token_cache() -> None:
    global _token
    _token = None


def _access_token() -> str:
    global _token
    if _token and _token[1] > time.monotonic() + 60:
        return _token[0]
    if not configured():
        raise MeetingIntegrationError(
            "Zoom is not set up on this server. Paste a Zoom link instead."
        )
    with http.client() as client:
        response = client.post(
            TOKEN_URL,
            params={"grant_type": "account_credentials", "account_id": settings.zoom_account_id},
            auth=(settings.zoom_client_id or "", settings.zoom_client_secret or ""),
        )
    if response.status_code != 200:
        raise MeetingIntegrationError(
            f"Zoom refused the app credentials: {http.error_detail(response)}"
        )
    body = response.json()
    _token = (body["access_token"], time.monotonic() + int(body.get("expires_in", 3600)))
    return _token[0]


def create_meeting(
    user: str, *, title: str, starts_at: datetime, duration_minutes: int
) -> MeetingDetails:
    token = _access_token()
    payload = {
        "topic": title[:200],
        "type": 2,  # a scheduled, one-time meeting
        "start_time": utc_iso(starts_at),
        "timezone": "UTC",
        "duration": duration_minutes,
        "settings": {"join_before_host": False, "waiting_room": True},
    }
    with http.client() as client:
        response = client.post(
            f"{API}/users/{quote(user, safe='@')}/meetings",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
    if response.status_code not in (200, 201):
        raise MeetingIntegrationError(
            f"Zoom could not create the meeting: {http.error_detail(response)}"
        )
    body = response.json()
    meeting_id = str(body["id"])
    return MeetingDetails(
        join_url=body["join_url"],
        meeting_id=meeting_id,
        passcode=body.get("password") or None,
        provider_ref=meeting_id,
    )


def fetch_participants(meeting_id: str) -> list[Participant]:
    """Zoom's participant report: one row per join, so a person who rejoined appears more than
    once; rows are merged by email (or name) and their durations added up."""
    token = _access_token()
    people: dict[str, dict] = {}
    page_token = ""
    with http.client() as client:
        while True:
            params: dict[str, str | int] = {"page_size": 300}
            if page_token:
                params["next_page_token"] = page_token
            response = client.get(
                f"{API}/report/meetings/{quote(meeting_id, safe='')}/participants",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
            if response.status_code == 404:
                raise MeetingIntegrationError(
                    "Zoom has no report for this meeting yet. "
                    "Reports appear a few minutes after it ends."
                )
            if response.status_code != 200:
                raise MeetingIntegrationError(
                    f"Zoom could not return the attendance report: {http.error_detail(response)}"
                )
            body = response.json()
            for row in body.get("participants", []):
                email = (row.get("user_email") or "").strip().lower() or None
                name = row.get("name") or email or "Unknown"
                merge_participant(
                    people,
                    key=email or name.lower(),
                    name=name,
                    email=email,
                    joined_at=parse_time(row.get("join_time")),
                    minutes=int(row.get("duration") or 0) / 60,  # seconds
                )
            page_token = body.get("next_page_token") or ""
            if not page_token:
                break
    return to_participants(people)
