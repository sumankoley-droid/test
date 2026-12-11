"""Time helpers. Every DATETIME column stores naive UTC; dates shown to users use APP_TIMEZONE."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def local_today() -> date:
    return datetime.now(ZoneInfo(settings.app_timezone)).date()
