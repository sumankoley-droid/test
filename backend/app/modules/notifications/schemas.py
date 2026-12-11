from pydantic import BaseModel, ConfigDict

from app.core.fields import UTCDateTime


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message: str
    link: str | None
    is_read: bool
    created_at: UTCDateTime


class UnreadCount(BaseModel):
    unread: int
