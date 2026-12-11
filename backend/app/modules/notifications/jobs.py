from datetime import datetime

from sqlalchemy.orm import Session

from app.jobs.registry import job
from app.modules.notifications.channels import deliver_pending


@job("deliver-messages", every_minutes=1)
def deliver_messages(db: Session, now: datetime) -> None:
    """Send queued email and SMS."""
    deliver_pending(db)
