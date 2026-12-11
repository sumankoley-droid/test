from typing import Any

from pydantic import BaseModel, Field


class DashboardStats(BaseModel):
    pending_teachers: int
    approved_teachers: int
    students: int
    active_bookings: int
    total_bookings: int


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class OptionalReason(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class SettingInfo(BaseModel):
    key: str
    value: Any
    default: Any
    kind: str
    label: str
    group: str
    minimum: float | None
    maximum: float | None


class SettingsUpdate(BaseModel):
    values: dict[str, Any]
