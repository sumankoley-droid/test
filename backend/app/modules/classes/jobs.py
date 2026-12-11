"""Background jobs for the classes module (registered with @job, see app/jobs/registry.py)."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.jobs.registry import job
from app.modules.attendance import service as attendance_service
from app.modules.classes import service


@job("class-reminders", every_minutes=1)
def class_reminders(db: Session, now: datetime) -> None:
    """Reminders 1 hour and 10 minutes before each class."""
    service.send_due_reminders(db, now)


@job("class-status", every_minutes=1)
def class_status(db: Session, now: datetime) -> None:
    """Scheduled -> Live -> Completed; on completion every invitee gets an attendance record."""
    service.mark_live(db, now)
    attendance_service.finalize_due_classes(db, now)
