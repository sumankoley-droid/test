"""Sending email (SMTP) and SMS (console or Twilio). Called only by the delivery job."""

import logging
import smtplib
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.modules.notifications.models import Channel, DeliveryStatus, OutboundMessage

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5


def send_email(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    smtp_class = smtplib.SMTP_SSL if settings.smtp_ssl else smtplib.SMTP
    with smtp_class(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        if settings.smtp_starttls and not settings.smtp_ssl:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(message)


def send_sms(to: str, body: str) -> None:
    if settings.sms_provider == "console":
        logger.info("SMS to %s: %s", to, body)
        return
    if settings.sms_provider == "twilio":
        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
            data={"To": to, "From": settings.twilio_from_number, "Body": body},
            auth=(settings.twilio_account_sid or "", settings.twilio_auth_token or ""),
            timeout=20,
        )
        response.raise_for_status()
        return
    raise RuntimeError("SMS is not configured (SMS_PROVIDER=none)")


def deliver_pending(db: Session, limit: int = 100) -> int:
    """Send queued messages. Failures are retried on later runs, up to MAX_ATTEMPTS."""
    pending = db.scalars(
        select(OutboundMessage)
        .where(OutboundMessage.status == DeliveryStatus.PENDING)
        .order_by(OutboundMessage.id)
        .limit(limit)
    ).all()
    sent = 0
    for message in pending:
        message.attempts += 1
        try:
            if message.channel == Channel.EMAIL:
                send_email(message.recipient, message.subject, message.body)
            else:
                send_sms(message.recipient, message.body)
        except Exception as exc:  # any transport error: record it and retry later
            message.last_error = str(exc)[:500]
            if message.attempts >= MAX_ATTEMPTS:
                message.status = DeliveryStatus.FAILED
            logger.warning("Delivery of message %s failed: %s", message.id, exc)
        else:
            message.status = DeliveryStatus.SENT
            message.sent_at = utcnow()
            message.last_error = None
            sent += 1
        db.commit()  # one message at a time, so a crash never re-sends a delivered message
    return sent
