from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.core.fields import ShortText, UTCDateTime
from app.modules.bookings.models import BookingStatus, FeePlan, LessonMode

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class BookingCreate(BaseModel):
    teacher_id: int
    subject: ShortText
    class_level: ShortText
    mode: LessonMode
    preferred_days: list[Weekday] = Field(min_length=1, max_length=7)
    preferred_time: str = Field(min_length=1, max_length=50, examples=["5:00 PM - 6:00 PM"])
    start_date: date
    message: str | None = Field(default=None, max_length=1000)


class BookingNote(BaseModel):
    note: str | None = Field(default=None, max_length=1000)


class BookingAccept(BookingNote):
    fee_plan: FeePlan = FeePlan.MONTHLY


class FeeOptions(BaseModel):
    """The teacher's fees per plan (None = the teacher does not offer that plan)."""

    monthly: Decimal | None
    one_time: Decimal | None
    per_class: Decimal | None


class BookingCancel(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class ContactInfo(BaseModel):
    name: str
    email: str
    phone: str


class BookingRead(BaseModel):
    id: int
    status: BookingStatus
    subject: str
    class_level: str
    mode: LessonMode
    preferred_days: list[str]
    preferred_time: str
    start_date: date
    message: str | None
    teacher_note: str | None
    fee_plan: FeePlan | None
    fee_amount: Decimal | None
    fee_options: FeeOptions
    teacher_id: int
    teacher_name: str
    student_id: int
    student_name: str
    # The other side's contact details: only once the booking is accepted (Section 4).
    contact: ContactInfo | None
    has_review: bool
    created_at: UTCDateTime
    responded_at: UTCDateTime | None
    completed_at: UTCDateTime | None
    cancelled_at: UTCDateTime | None
    cancel_reason: str | None


class TeacherStudent(BaseModel):
    """A student of the logged-in teacher (accepted or completed booking)."""

    id: int
    name: str
    email: str
    phone: str
    booking_id: int
    booking_status: BookingStatus
    subject: str
