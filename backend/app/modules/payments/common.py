"""Small helpers shared by the payments service files: money, periods, the ledger."""

import re
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import RuleViolation
from app.modules.payments.models import LedgerEntry, LedgerEntryType
from app.modules.users.models import User, UserRole

CENT = Decimal("0.01")
_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def money(value: Any) -> Decimal:
    """Round to paise. Accepts Decimal, int, float (settings) or None (= 0)."""
    if value is None:
        return Decimal("0.00")
    if isinstance(value, float):
        value = str(value)
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def format_inr(value: Any, symbol: str = "₹") -> str:
    """Indian digit grouping: 125000.5 -> ₹1,25,000.50. PDFs pass symbol="Rs. " because the
    built-in PDF fonts have no rupee sign."""
    amount = money(value)
    sign = "-" if amount < 0 else ""
    whole, fraction = f"{abs(amount):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups) + "," + tail
    return f"{sign}{symbol}{whole}" + ("" if fraction == "00" else f".{fraction}")


def _zone() -> ZoneInfo:
    return ZoneInfo(settings.app_timezone)


def local_date(moment: datetime) -> date:
    """The platform-time-zone date of a naive-UTC timestamp."""
    return moment.replace(tzinfo=UTC).astimezone(_zone()).date()


def local_text(moment: datetime | None, with_time: bool = True) -> str:
    if moment is None:
        return "—"
    local = moment.replace(tzinfo=UTC).astimezone(_zone())
    return local.strftime("%d %b %Y, %H:%M") if with_time else local.strftime("%d %b %Y")


def day_start_utc(day: date) -> datetime:
    """Naive UTC instant when `day` starts in the platform time zone."""
    return datetime.combine(day, time.min, tzinfo=_zone()).astimezone(UTC).replace(tzinfo=None)


def period_of(day: date) -> str:
    return f"{day:%Y-%m}"


def check_period(period: str) -> str:
    if not _PERIOD.match(period):
        raise RuleViolation("A month looks like 2026-12", code="invalid_month")
    return period


def period_bounds(period: str) -> tuple[date, date]:
    """First and last day of a YYYY-MM period."""
    first = date(int(period[:4]), int(period[5:7]), 1)
    next_first = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return first, next_first - timedelta(days=1)


def previous_period(period: str) -> str:
    first, _ = period_bounds(period)
    return period_of(first - timedelta(days=1))


def period_label(period: str) -> str:
    first, _ = period_bounds(period)
    return first.strftime("%B %Y")


def period_window_utc(period: str) -> tuple[datetime, datetime]:
    """[start, end) of a month in the platform time zone, as naive UTC instants."""
    first, last = period_bounds(period)
    return day_start_utc(first), day_start_utc(last + timedelta(days=1))


def add_ledger(
    db: Session,
    entry_type: LedgerEntryType,
    amount: Decimal,
    *,
    teacher_profile_id: int | None = None,
    payment_id: int | None = None,
    refund_id: int | None = None,
    payout_id: int | None = None,
    note: str | None = None,
) -> None:
    """Append to the permanent transaction log (never updated or deleted)."""
    db.add(
        LedgerEntry(
            entry_type=entry_type,
            amount=money(amount),
            teacher_profile_id=teacher_profile_id,
            payment_id=payment_id,
            refund_id=refund_id,
            payout_id=payout_id,
            note=note[:255] if note else None,
        )
    )


def admin_user_ids(db: Session) -> list[int]:
    stmt = select(User.id).where(User.role == UserRole.ADMIN, User.is_active.is_(True))
    return list(db.scalars(stmt))
