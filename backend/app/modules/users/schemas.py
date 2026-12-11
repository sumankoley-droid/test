from pydantic import BaseModel, ConfigDict

from app.core.fields import Name, Phone, UTCDateTime
from app.modules.users.models import UserRole


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    role: UserRole
    is_active: bool
    created_at: UTCDateTime


class UserUpdate(BaseModel):
    name: Name | None = None
    phone: Phone | None = None
