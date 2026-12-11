from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.fields import UTCDateTime
from app.modules.attendance.models import AttendanceSource, AttendanceStatus, LeaveStatus
from app.modules.classes.models import ClassStatus


class AttendanceSummary(BaseModel):
    held: int  # completed classes the student was invited to
    present: int
    late: int
    absent: int
    excused: int
    percent: float | None  # (present + late) / (held - excused); None when nothing counts yet


class SheetEntry(BaseModel):
    student_id: int
    name: str
    email: str
    status: AttendanceStatus | None  # None: not marked yet
    source: AttendanceSource | None
    join_time: UTCDateTime | None
    edited_at: UTCDateTime | None


class AttendanceSheet(BaseModel):
    class_id: int
    title: str
    subject: str
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    status: ClassStatus
    can_edit: bool
    edit_deadline: UTCDateTime | None  # for teachers; admins can always edit
    has_provider_report: bool  # Meet/Zoom attendance can be imported
    entries: list[SheetEntry]
    summary: AttendanceSummary


class MarkEntry(BaseModel):
    student_id: int
    status: AttendanceStatus


class MarkRequest(BaseModel):
    entries: list[MarkEntry] = Field(min_length=1, max_length=500)


class AttendanceChangeRead(BaseModel):
    id: int
    student_id: int
    student_name: str
    old_status: AttendanceStatus | None
    new_status: AttendanceStatus
    source: AttendanceSource
    changed_by_name: str | None  # None: the system
    changed_at: UTCDateTime
    note: str | None


class QrCodeRead(BaseModel):
    data_uri: str  # an SVG image to show in class
    url: str  # what the QR code opens
    expires_at: UTCDateTime


class ScanRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2000)


class ScanResult(BaseModel):
    class_id: int
    class_title: str
    status: AttendanceStatus


class ImportResult(BaseModel):
    matched: int  # invited students found in the Meet/Zoom report
    updated: int  # attendance records changed
    unmatched: list[str]  # participant names that match no invited student


class TeacherAttendanceRow(BaseModel):
    teacher_id: int
    teacher_name: str
    summary: AttendanceSummary


class MonthAttendance(BaseModel):
    month: str  # YYYY-MM
    summary: AttendanceSummary


class CalendarEntry(BaseModel):
    date: date  # in the platform time zone
    class_id: int
    title: str
    subject: str
    teacher_name: str
    starts_at: UTCDateTime
    status: AttendanceStatus


class StudentReport(BaseModel):
    minimum_percent: float
    overall: AttendanceSummary
    by_teacher: list[TeacherAttendanceRow]
    monthly: list[MonthAttendance]  # newest first
    month: str  # the month shown in `days`
    days: list[CalendarEntry]


class StudentAttendanceRow(BaseModel):
    student_id: int
    name: str
    email: str
    summary: AttendanceSummary
    below_minimum: bool


class ClassAttendanceRow(BaseModel):
    class_id: int
    title: str
    subject: str
    starts_at: UTCDateTime
    teacher_name: str
    summary: AttendanceSummary


class AdminTeacherRow(BaseModel):
    teacher_id: int
    name: str
    classes_held: int
    summary: AttendanceSummary


class AdminOverview(BaseModel):
    minimum_percent: float
    totals: AttendanceSummary
    teachers: list[AdminTeacherRow]
    students: list[StudentAttendanceRow]  # lowest attendance first


class LeaveCreate(BaseModel):
    """Leave for one class (class_id), or for one teacher's classes on a date."""

    class_id: int | None = None
    teacher_id: int | None = None
    leave_date: date | None = None
    reason: str = Field(min_length=5, max_length=1000)

    @model_validator(mode="after")
    def _one_target(self) -> "LeaveCreate":
        by_class = self.class_id is not None
        by_date = self.teacher_id is not None and self.leave_date is not None
        if by_class == by_date:
            raise ValueError("Choose a class, or a teacher and a date")
        return self


class LeaveDecision(BaseModel):
    note: str | None = Field(default=None, max_length=255)


class LeaveRead(BaseModel):
    id: int
    student_id: int
    student_name: str
    teacher_id: int
    teacher_name: str
    class_id: int | None
    class_title: str | None
    class_starts_at: UTCDateTime | None
    leave_date: date | None
    reason: str
    status: LeaveStatus
    teacher_note: str | None
    created_at: UTCDateTime
    decided_at: UTCDateTime | None


ExportKind = Literal["students", "classes"]
AdminExportKind = Literal["teachers", "students"]
