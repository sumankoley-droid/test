"""Fee-based access rule (Section 16.9): a student whose fees are overdue beyond a set number
of days can be blocked from joining classes and taking tests until they pay."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import local_today
from app.modules.admin.platform_settings import get_setting
from app.modules.payments.models import OPEN_DUE_STATUSES, FeeDue


def is_blocked_for_overdue(db: Session, student_id: int) -> bool:
    """True when fees.block_after_overdue_days is set (above 0) and the student has an unpaid
    fee whose due date is more than that many days ago."""
    days = int(get_setting(db, "fees.block_after_overdue_days"))
    if days <= 0:
        return False
    cutoff = local_today() - timedelta(days=days)
    overdue = db.scalar(
        select(FeeDue.id)
        .where(
            FeeDue.student_id == student_id,
            FeeDue.status.in_(OPEN_DUE_STATUSES),
            FeeDue.due_date < cutoff,
        )
        .limit(1)
    )
    return overdue is not None
