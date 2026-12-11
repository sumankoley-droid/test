from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.demo import is_demo_email
from app.core.exceptions import NotFound
from app.core.pagination import PageParams, paginate
from app.modules.notifications.models import Channel, Notification, OutboundMessage
from app.modules.users.models import User


def notify(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    link: str | None = None,
    *,
    email: bool = True,
    sms: bool = False,
) -> None:
    """Record an in-app notification and queue email/SMS copies, inside the caller's
    transaction (the caller commits). Email goes out when SMTP is configured; pass sms=True
    for messages important enough for a text (reminders, payment confirmations). Demo accounts
    get the in-app notification only (app.core.demo)."""
    db.add(Notification(user_id=user_id, title=title, message=message, link=link))
    want_email = email and settings.email_enabled
    want_sms = sms and settings.sms_enabled
    if not (want_email or want_sms):
        return
    user = db.get(User, user_id)
    if user is None or is_demo_email(user.email):
        return
    if want_email:
        queue_email(db, user.email, title, _email_body(user.name, message, link), user_id=user.id)
    if want_sms and user.phone:
        queue_sms(db, user.phone, f"{settings.platform_name}: {title}. {message}", user_id=user.id)


def notify_parent(
    db: Session, student: User, title: str, message: str, *, sms: bool = False
) -> None:
    """Alert a student's parent (results, low attendance). Parents have no account, so this is
    email and SMS only, sent to the contact details on the student's profile."""
    if is_demo_email(student.email):  # made-up student, made-up parent
        return
    body = f"{title}\n\n{message}\n\nStudent: {student.name}\n\n— {settings.platform_name}"
    if student.parent_email and settings.email_enabled:
        queue_email(db, student.parent_email, f"{title} ({student.name})", body)
    if sms and student.parent_phone and settings.sms_enabled:
        queue_sms(
            db,
            student.parent_phone,
            f"{settings.platform_name}: {title} ({student.name}). {message}",
        )


def queue_email(
    db: Session, to: str, subject: str, body: str, *, user_id: int | None = None
) -> None:
    db.add(
        OutboundMessage(
            channel=Channel.EMAIL, recipient=to, subject=subject[:200], body=body, user_id=user_id
        )
    )


def queue_sms(db: Session, to: str, body: str, *, user_id: int | None = None) -> None:
    db.add(
        OutboundMessage(
            channel=Channel.SMS, recipient=to, subject="SMS", body=body[:600], user_id=user_id
        )
    )


def _email_body(name: str, message: str, link: str | None) -> str:
    lines = [f"Hello {name},", "", message]
    if link:
        lines += ["", f"Open: {settings.public_app_url}{link}"]
    lines += ["", f"— {settings.platform_name}"]
    return "\n".join(lines)


def list_mine(
    db: Session, user: User, params: PageParams, unread_only: bool = False
) -> tuple[list[Notification], int]:
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return paginate(db, stmt.order_by(Notification.id.desc()), params)


def unread_count(db: Session, user: User) -> int:
    stmt = select(func.count(Notification.id)).where(
        Notification.user_id == user.id, Notification.is_read.is_(False)
    )
    return db.scalar(stmt) or 0


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFound("Notification not found")
    notification.is_read = True
    db.commit()
    return notification


def mark_all_read(db: Session, user: User) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
