"""Types shared by the meeting providers and their callers."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.exceptions import RuleViolation


class MeetingIntegrationError(RuleViolation):
    code = "meeting_integration"


@dataclass(frozen=True)
class MeetingDetails:
    join_url: str
    meeting_id: str | None = None  # Zoom meeting number, or the Meet code
    passcode: str | None = None
    provider_ref: str | None = None  # what fetch_participants needs to find the meeting again


@dataclass(frozen=True)
class Participant:
    name: str
    email: str | None
    joined_at: datetime  # naive UTC
    minutes_attended: int


def parse_time(value: str | None) -> datetime | None:
    """An RFC 3339 timestamp from Zoom or Google as naive UTC (None if missing or unreadable)."""
    if not value:
        return None
    text = re.sub(r"(\.\d{6})\d+", r"\1", value.strip()).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def utc_iso(value: datetime) -> str:
    """Naive UTC -> '2026-12-20T11:30:00Z'."""
    return value.replace(microsecond=0).isoformat() + "Z"


def merge_participant(
    people: dict[str, dict],
    key: str,
    name: str,
    email: str | None,
    joined_at: datetime | None,
    minutes: float,
) -> None:
    """Fold repeated rows for one person (they left and rejoined) into one entry."""
    if joined_at is None:
        return
    entry = people.get(key)
    if entry is None:
        people[key] = {"name": name, "email": email, "joined_at": joined_at, "minutes": minutes}
        return
    entry["minutes"] += minutes
    entry["joined_at"] = min(entry["joined_at"], joined_at)
    entry["email"] = entry["email"] or email


def to_participants(people: dict[str, dict]) -> list[Participant]:
    return sorted(
        (
            Participant(
                name=p["name"],
                email=p["email"],
                joined_at=p["joined_at"],
                minutes_attended=max(0, round(p["minutes"])),
            )
            for p in people.values()
        ),
        key=lambda p: p.joined_at,
    )
