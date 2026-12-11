"""Background jobs for the attendance module (registered with @job, see app/jobs/registry.py)."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.jobs.registry import job
from app.modules.attendance import service


@job("low-attendance-alerts", every_minutes=360)
def low_attendance_alerts(db: Session, now: datetime) -> None:
    """Alert students (and parents) below the minimum attendance, at most once a month."""
    service.send_low_attendance_alerts(db, now)
