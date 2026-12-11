"""Time helpers. Every DATETIME column stores naive UTC; dates shown to users use APP_TIMEZONE."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings


def utcnow() -> datetime:
    """Naive UTC, to the whole second. MySQL/MariaDB DATETIME columns keep no fractions, so a
    value returned right after saving matches what is read back later (e.g. a test deadline)."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def local_today() -> date:
    return datetime.now(ZoneInfo(settings.app_timezone)).date()
