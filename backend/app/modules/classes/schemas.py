from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.core.fields import ShortText, UTCDateTime, UTCDateTimeIn
from app.modules.attendance.models import AttendanceStatus
from app.modules.batches.schemas import Audience
from app.modules.classes.models import ClassPlatform, ClassStatus

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
ClassView = Literal["upcoming", "today", "past", "all"]

MIN_DURATION = 15
MAX_DURATION = 480


class RepeatRule(BaseModel):
    """A recurring series: the same time on the chosen weekdays until `until` (inclusive)."""

    weekdays: list[Weekday] = Field(min_length=1, max_length=7)
    until: date
    # With automatic links: one meeting per class instead of one shared meeting.
    link_per_class: bool = False


class ClassCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    topic: str | None = Field(default=None, max_length=255)
    subject: ShortText
    starts_at: UTCDateTimeIn
    duration_minutes: int = Field(ge=MIN_DURATION, le=MAX_DURATION)
    platform: ClassPlatform
    # Option 1: the teacher pastes a link. Option 2: auto_create_link (Section 14.3).
    meeting_url: str | None = Field(default=None, max_length=500)
    meeting_id: str | None = Field(default=None, max_length=50)
    passcode: str | None = Field(default=None, max_length=50)
    auto_create_link: bool = False
    audience: Audience
    notes: str | None = Field(default=None, max_length=5000)
    repeat: RepeatRule | None = None


class ClassUpdate(BaseModel):
    """Details that can change before the class starts. The time changes by rescheduling."""

    title: str = Field(min_length=2, max_length=200)
    topic: str | None = Field(default=None, max_length=255)
    subject: ShortText
    platform: ClassPlatform
    meeting_url: str = Field(min_length=10, max_length=500)
    meeting_id: str | None = Field(default=None, max_length=50)
    passcode: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=5000)


class RescheduleRequest(BaseModel):
    starts_at: UTCDateTimeIn
    duration_minutes: int | None = Field(default=None, ge=MIN_DURATION, le=MAX_DURATION)


class CancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)
    whole_series: bool = False  # also cancel the later classes of the same series


class RecordingUpdate(BaseModel):
    recording_url: str = Field(min_length=10, max_length=500)


class MaterialLinkCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=10, max_length=500)


class MaterialRead(BaseModel):
    id: int
    title: str
    url: str | None
    has_file: bool
    original_name: str | None
    created_at: UTCDateTime


class InviteeRead(BaseModel):
    id: int
    name: str
    email: str


class ClassSummary(BaseModel):
    id: int
    title: str
    topic: str | None
    subject: str
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    duration_minutes: int
    platform: ClassPlatform
    status: ClassStatus
    teacher_id: int
    teacher_name: str
    invitee_count: int
    series_id: str | None
    has_recording: bool
    materials_count: int
    join_opens_at: UTCDateTime
    can_join: bool  # students: the Join button is active now
    my_attendance: AttendanceStatus | None  # students: their attendance, once recorded
    cancel_reason: str | None


class ClassDetail(ClassSummary):
    notes: str | None
    # Teachers and admins only; students get the link from POST /classes/{id}/join.
    meeting_url: str | None
    meeting_id: str | None
    passcode: str | None
    link_auto_created: bool
    recording_url: str | None
    rescheduled_at: UTCDateTime | None
    materials: list[MaterialRead]
    invitees: list[InviteeRead]  # empty for students
    can_edit: bool  # the teacher can still edit, reschedule or cancel it


class JoinInfo(BaseModel):
    meeting_url: str
    meeting_id: str | None
    passcode: str | None
    attendance_status: AttendanceStatus
