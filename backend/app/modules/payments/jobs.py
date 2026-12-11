"""Background jobs for fees (Section 16.5). Both are idempotent and run hourly."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.jobs.registry import job
from app.modules.payments import service


@job("fee-dues", every_minutes=60)
def create_fee_dues(db: Session, now: datetime) -> None:
    """Monthly and per-class dues once the billing day (fees.due_day) has come."""
    service.create_monthly_dues(db, now)


@job("fee-reminders", every_minutes=60)
def fee_reminders(db: Session, now: datetime) -> None:
    """Reminders, Due -> Overdue, and late fees after the grace period."""
    service.process_due_reminders(db, now)
