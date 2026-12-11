"""Automatic Google Meet / Zoom links and participant reports (Sections 14.3 and 17.2).

The classes and attendance modules call only the two functions below. When a provider is not
set up they raise MeetingIntegrationError, and teachers paste links by hand (Option 1).
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.crypto import decrypt_text
from app.modules.classes.models import ClassPlatform
from app.modules.integrations import google, zoom
from app.modules.integrations.common import MeetingDetails, MeetingIntegrationError, Participant
from app.modules.integrations.models import MeetingAccount, MeetingProvider

__all__ = [
    "MeetingDetails",
    "MeetingIntegrationError",
    "Participant",
    "create_meeting",
    "fetch_participants",
]


def get_account(
    db: Session, teacher_profile_id: int, provider: MeetingProvider
) -> MeetingAccount | None:
    return db.scalars(
        select(MeetingAccount).where(
            MeetingAccount.teacher_profile_id == teacher_profile_id,
            MeetingAccount.provider == provider,
        )
    ).first()


def _google_refresh_token(db: Session, teacher_profile_id: int) -> str:
    if not google.configured():
        raise MeetingIntegrationError(
            "Google Meet is not set up on this server. Paste a Meet link instead."
        )
    account = get_account(db, teacher_profile_id, MeetingProvider.GOOGLE)
    if account is None or not account.refresh_token_encrypted:
        raise MeetingIntegrationError(
            "Connect your Google account on the Meet and Zoom page first."
        )
    try:
        return decrypt_text(account.refresh_token_encrypted)
    except ValueError:
        raise MeetingIntegrationError(
            "Connect your Google account again on the Meet and Zoom page."
        ) from None


def _zoom_user(db: Session, teacher_profile_id: int) -> str:
    account = get_account(db, teacher_profile_id, MeetingProvider.ZOOM)
    return account.account_email if account and account.account_email else "me"


def create_meeting(
    db: Session,
    teacher_profile_id: int,
    platform: ClassPlatform,
    *,
    title: str,
    starts_at: datetime,
    duration_minutes: int,
) -> MeetingDetails:
    """Create a meeting for a class starting at `starts_at` (naive UTC)."""
    if platform == ClassPlatform.ZOOM:
        return zoom.create_meeting(
            _zoom_user(db, teacher_profile_id),
            title=title,
            starts_at=starts_at,
            duration_minutes=duration_minutes,
        )
    if platform == ClassPlatform.GOOGLE_MEET:
        return google.create_meeting(
            _google_refresh_token(db, teacher_profile_id),
            title=title,
            starts_at=starts_at,
            duration_minutes=duration_minutes,
        )
    raise MeetingIntegrationError("Unknown meeting platform")


def fetch_participants(
    db: Session, teacher_profile_id: int, platform: ClassPlatform, provider_ref: str
) -> list[Participant]:
    """Who joined a finished meeting. Zoom gives emails; Google Meet gives display names only."""
    if not provider_ref:
        raise MeetingIntegrationError(
            "This class's link was not created automatically, so there is no report."
        )
    if platform == ClassPlatform.ZOOM:
        return zoom.fetch_participants(provider_ref)
    if platform == ClassPlatform.GOOGLE_MEET:
        return google.fetch_participants(
            _google_refresh_token(db, teacher_profile_id), provider_ref
        )
    raise MeetingIntegrationError("Unknown meeting platform")
