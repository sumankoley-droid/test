"""Reusable Pydantic field types."""

import re
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, PlainSerializer, StringConstraints


def _strip_phone(value: object) -> object:
    return re.sub(r"[\s()-]", "", value) if isinstance(value, str) else value


def _as_utc_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


Phone = Annotated[str, BeforeValidator(_strip_phone), StringConstraints(pattern=r"^\+?\d{10,15}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

# Database datetimes are naive UTC; send them to clients with an explicit "Z".
UTCDateTime = Annotated[datetime, PlainSerializer(_as_utc_iso, return_type=str, when_used="json")]


def _to_naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value


# For datetimes sent BY clients. Send ISO 8601 with an offset ("2026-12-20T11:30:00Z" or
# "...+05:30"); it is stored as naive UTC. A value without an offset is taken as UTC.
UTCDateTimeIn = Annotated[datetime, AfterValidator(_to_naive_utc)]
