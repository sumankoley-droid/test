"""Google Meet through each teacher's own Google account (OAuth 2.0 with offline access).

Setup (Google Cloud console):
- enable the "Google Calendar API" and the "Google Meet REST API";
- configure the OAuth consent screen with the scopes in SCOPES below;
- create an OAuth client of type "Web application" with this authorised redirect URI:
  {PUBLIC_APP_URL}/api/v1/integrations/google/callback
- put the client ID and secret in GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.

Limit: the Meet API reports participants' display names, not their emails, so attendance is
matched by name.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode

import jwt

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

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
MEET_API = "https://meet.googleapis.com/v2"
SCOPES = (
    "openid",
    "email",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/meetings.space.readonly",
)


@dataclass(frozen=True)
class GoogleGrant:
    refresh_token: str
    email: str | None


def configured() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def redirect_uri() -> str:
    return (
        f"{settings.public_app_url.rstrip('/')}{settings.api_prefix}/integrations/google/callback"
    )


def authorize_url(state: str) -> str:
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",  # always return a refresh token
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str) -> GoogleGrant:
    with http.client() as client:
        response = client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri(),
                "grant_type": "authorization_code",
            },
        )
    if response.status_code != 200:
        raise MeetingIntegrationError(f"Google refused the sign-in: {http.error_detail(response)}")
    body = response.json()
    refresh_token = body.get("refresh_token")
    if not refresh_token:
        raise MeetingIntegrationError("Google did not grant offline access", code="no_offline")
    return GoogleGrant(
        refresh_token=refresh_token, email=_email_from_id_token(body.get("id_token"))
    )


def _email_from_id_token(id_token: str | None) -> str | None:
    """The ID token came straight from Google's token endpoint over TLS, so its claims can be
    read without checking the signature again."""
    if not id_token:
        return None
    try:
        claims = jwt.decode(id_token, options={"verify_signature": False})
    except jwt.PyJWTError:
        return None
    email = claims.get("email")
    return email.lower() if isinstance(email, str) else None


def _access_token(refresh_token: str) -> str:
    with http.client() as client:
        response = client.post(
            TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
    if response.status_code != 200:
        if "invalid_grant" in response.text:
            raise MeetingIntegrationError(
                "Google access was withdrawn. "
                "Connect your Google account again on the Meet and Zoom page."
            )
        raise MeetingIntegrationError(f"Google sign-in failed: {http.error_detail(response)}")
    return response.json()["access_token"]


def revoke(refresh_token: str) -> None:
    """Best effort: tell Google to forget the grant when a teacher disconnects."""
    try:
        with http.client() as client:
            client.post(REVOKE_URL, params={"token": refresh_token})
    except Exception:  # network errors must not block disconnecting
        pass


def create_meeting(
    refresh_token: str, *, title: str, starts_at: datetime, duration_minutes: int
) -> MeetingDetails:
    token = _access_token(refresh_token)
    event = {
        "summary": title[:250],
        "start": {"dateTime": utc_iso(starts_at), "timeZone": "UTC"},
        "end": {
            "dateTime": utc_iso(starts_at + timedelta(minutes=duration_minutes)),
            "timeZone": "UTC",
        },
        "conferenceData": {
            "createRequest": {
                "requestId": uuid.uuid4().hex,
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }
    with http.client() as client:
        response = client.post(
            EVENTS_URL,
            params={"conferenceDataVersion": 1},
            json=event,
            headers={"Authorization": f"Bearer {token}"},
        )
    if response.status_code != 200:
        raise MeetingIntegrationError(
            f"Google could not create the meeting: {http.error_detail(response)}"
        )
    body = response.json()
    link = body.get("hangoutLink")
    code = (body.get("conferenceData") or {}).get("conferenceId")
    if not link or not code:
        raise MeetingIntegrationError(
            "Google created the event but has no Meet link yet. Try again."
        )
    # The event ID is kept too, so the calendar event can be found later.
    return MeetingDetails(
        join_url=link, meeting_id=code, passcode=None, provider_ref=f"{code}|{body.get('id', '')}"
    )


def fetch_participants(refresh_token: str, provider_ref: str) -> list[Participant]:
    token = _access_token(refresh_token)
    meeting_code = provider_ref.split("|")[0]
    headers = {"Authorization": f"Bearer {token}"}
    people: dict[str, dict] = {}
    with http.client() as client:
        response = client.get(
            f"{MEET_API}/conferenceRecords",
            params={"filter": f'space.meeting_code = "{meeting_code}"'},
            headers=headers,
        )
        if response.status_code != 200:
            raise MeetingIntegrationError(
                f"Google could not return the meeting records: {http.error_detail(response)}"
            )
        records = response.json().get("conferenceRecords", [])
        if not records:
            raise MeetingIntegrationError(
                "Google has no record of this meeting yet. Records appear after the meeting ends."
            )
        for record in records:
            page_token = ""
            while True:
                params: dict[str, str | int] = {"pageSize": 250}
                if page_token:
                    params["pageToken"] = page_token
                response = client.get(
                    f"{MEET_API}/{record['name']}/participants", params=params, headers=headers
                )
                if response.status_code != 200:
                    raise MeetingIntegrationError(
                        f"Google could not return the participants: {http.error_detail(response)}"
                    )
                body = response.json()
                for row in body.get("participants", []):
                    person = (
                        row.get("signedinUser")
                        or row.get("anonymousUser")
                        or row.get("phoneUser")
                        or {}
                    )
                    name = person.get("displayName") or "Unknown"
                    start = parse_time(row.get("earliestStartTime"))
                    end = parse_time(row.get("latestEndTime")) or start
                    minutes = (end - start).total_seconds() / 60 if start and end else 0
                    merge_participant(
                        people,
                        key=person.get("user") or name.lower(),  # signed-in users have a stable id
                        name=name,
                        email=None,
                        joined_at=start,
                        minutes=minutes,
                    )
                page_token = body.get("nextPageToken") or ""
                if not page_token:
                    break
    return to_participants(people)
