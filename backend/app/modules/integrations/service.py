"""Connecting and disconnecting meeting accounts (the teacher's Meet and Zoom page)."""

import logging
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.core.crypto import decrypt_text, encrypt_text
from app.core.exceptions import RuleViolation
from app.modules.integrations import google, zoom
from app.modules.integrations.common import MeetingIntegrationError
from app.modules.integrations.meetings import get_account
from app.modules.integrations.models import MeetingAccount, MeetingProvider
from app.modules.integrations.schemas import IntegrationStatus, ProviderStatus
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole

logger = logging.getLogger(__name__)

STATE_PURPOSE = "google-connect"
STATE_LIFETIME = timedelta(minutes=10)


def status(db: Session, teacher: User) -> IntegrationStatus:
    profile = teachers_service.get_profile_for_user(db, teacher)
    google_account = get_account(db, profile.id, MeetingProvider.GOOGLE)
    zoom_account = get_account(db, profile.id, MeetingProvider.ZOOM)
    google_connected = bool(google_account and google_account.refresh_token_encrypted)
    return IntegrationStatus(
        google=ProviderStatus(
            configured=google.configured(),
            connected=google.configured() and google_connected,
            account_email=google_account.account_email if google_connected else None,
        ),
        zoom=ProviderStatus(
            configured=zoom.configured(),
            connected=zoom.configured(),  # platform-level app: nothing to connect per teacher
            account_email=zoom_account.account_email if zoom_account else None,
        ),
    )


def google_connect_url(db: Session, teacher: User) -> str:
    if not google.configured():
        raise RuleViolation("Google Meet is not set up on this server", code="not_configured")
    profile = teachers_service.get_profile_for_user(db, teacher)
    now = datetime.now(UTC)
    state = jwt.encode(
        {
            "sub": str(profile.id),
            "purpose": STATE_PURPOSE,
            "nonce": secrets.token_urlsafe(12),
            "iat": now,
            "exp": now + STATE_LIFETIME,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    return google.authorize_url(state)


def _profile_from_state(db: Session, state: str) -> TeacherProfile | None:
    try:
        claims = jwt.decode(
            state,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "purpose"]},
        )
    except jwt.PyJWTError:
        return None
    if claims.get("purpose") != STATE_PURPOSE:
        return None
    try:
        return db.get(TeacherProfile, int(claims["sub"]))
    except (TypeError, ValueError):
        return None


def complete_google_connect(
    db: Session, *, code: str | None, state: str | None, error: str | None, user: User | None
) -> str:
    """Handle Google's redirect. Returns "connected" or a short reason code for the page."""
    if error:
        return "denied"
    if not google.configured():
        return "not_configured"
    profile = _profile_from_state(db, state or "")
    if profile is None or not code:
        return "expired"
    # The state is signed for one teacher; the browser must also be logged in as that teacher.
    if user is None or user.role != UserRole.TEACHER or user.id != profile.user_id:
        return "session"
    try:
        grant = google.exchange_code(code)
    except MeetingIntegrationError as exc:
        logger.warning("Google connect failed for teacher %s: %s", profile.id, exc.message)
        return "no_offline" if exc.code == "no_offline" else "failed"

    account = get_account(db, profile.id, MeetingProvider.GOOGLE)
    if account is None:
        account = MeetingAccount(teacher_profile_id=profile.id, provider=MeetingProvider.GOOGLE)
        db.add(account)
    account.refresh_token_encrypted = encrypt_text(grant.refresh_token)
    account.account_email = grant.email
    account.connected_at = utcnow()
    db.commit()
    return "connected"


def disconnect_google(db: Session, teacher: User) -> None:
    profile = teachers_service.get_profile_for_user(db, teacher)
    account = get_account(db, profile.id, MeetingProvider.GOOGLE)
    if account is None:
        return
    encrypted = account.refresh_token_encrypted
    db.delete(account)
    db.commit()
    if encrypted:
        try:
            google.revoke(decrypt_text(encrypted))
        except ValueError:
            pass  # encrypted with an old key: nothing to revoke from here


def set_zoom_email(db: Session, teacher: User, email: str | None) -> None:
    profile = teachers_service.get_profile_for_user(db, teacher)
    account = get_account(db, profile.id, MeetingProvider.ZOOM)
    if email is None:
        if account is not None:
            db.delete(account)
            db.commit()
        return
    if account is None:
        account = MeetingAccount(teacher_profile_id=profile.id, provider=MeetingProvider.ZOOM)
        db.add(account)
    account.account_email = email.lower()
    account.connected_at = utcnow()
    db.commit()
