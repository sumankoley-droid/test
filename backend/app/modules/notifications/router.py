from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.core.pagination import Page, Pagination
from app.modules.notifications import service
from app.modules.notifications.models import Notification
from app.modules.notifications.schemas import NotificationRead, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationRead])
def list_notifications(
    user: CurrentUser, db: DbSession, page: Pagination, unread_only: bool = False
) -> Page[NotificationRead]:
    items, total = service.list_mine(db, user, page, unread_only)
    return Page(
        items=[NotificationRead.model_validate(n) for n in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: CurrentUser, db: DbSession) -> UnreadCount:
    return UnreadCount(unread=service.unread_count(db, user))


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(user: CurrentUser, db: DbSession) -> None:
    service.mark_all_read(db, user)


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_read(notification_id: int, user: CurrentUser, db: DbSession) -> Notification:
    return service.mark_read(db, user, notification_id)
