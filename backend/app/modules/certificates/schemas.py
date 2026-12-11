from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.fields import UTCDateTime
from app.modules.certificates.models import CertificateStatus, CertificateType

HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


class CertificateRead(BaseModel):
    id: int
    number: str
    type: CertificateType
    title: str
    student_id: int
    student_name: str
    teacher_name: str | None
    booking_id: int | None
    exam_id: int | None
    score_text: str | None
    grade: str | None
    rank: int | None
    period_start: date | None
    period_end: date | None
    issued_at: UTCDateTime
    status: CertificateStatus
    revoked_at: UTCDateTime | None
    revoke_reason: str | None
    verify_url: str  # what the QR code opens


class CertificateIssue(BaseModel):
    """Manual issue (Section 15.5) by a teacher (own students) or the admin (anyone)."""

    student_id: int
    type: CertificateType = CertificateType.PARTICIPATION
    title: str | None = Field(default=None, max_length=255)
    booking_id: int | None = None
    exam_id: int | None = None
    score_text: str | None = Field(default=None, max_length=100)
    grade: str | None = Field(default=None, max_length=10)
    rank: int | None = Field(default=None, ge=1, le=3)
    period_start: date | None = None
    period_end: date | None = None

    @model_validator(mode="after")
    def _check(self) -> "CertificateIssue":
        if self.type == CertificateType.COURSE_COMPLETION and self.booking_id is None:
            raise ValueError("A Course Completion certificate needs the booking it completes")
        if (
            self.type in (CertificateType.TEST_ACHIEVEMENT, CertificateType.MERIT)
            and self.exam_id is None
        ):
            raise ValueError("A test certificate needs the test it is for")
        if self.type == CertificateType.MERIT and self.rank is None:
            raise ValueError("A Merit certificate needs the rank (1, 2 or 3)")
        if self.type == CertificateType.PARTICIPATION and not (self.title and self.title.strip()):
            raise ValueError("Give the workshop or class the student took part in")
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("The end date is before the start date")
        return self


class RevokeRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=255)


class VerificationResult(BaseModel):
    """Public: only what a school or employer needs to check a certificate (Section 15.6)."""

    number: str
    status: CertificateStatus
    valid: bool
    type: CertificateType
    student_name: str
    title: str
    issued_on: date
    revoked_on: date | None


class SignatureStatus(BaseModel):
    has_signature: bool


class TemplateLayout(BaseModel):
    """Look of a certificate. Everything has a sensible default."""

    title: str | None = Field(default=None, max_length=80)  # e.g. "Certificate of Excellence"
    primary_color: str = Field(default="#1d45ad", pattern=HEX_COLOR)  # title and border
    accent_color: str = Field(default="#b7791f", pattern=HEX_COLOR)  # student's name
    text_color: str = Field(default="#1e293b", pattern=HEX_COLOR)
    font: Literal["Helvetica", "Times-Roman", "Courier"] = "Helvetica"
    show_border: bool = True
    footer_text: str | None = Field(default=None, max_length=200)


class TemplateWrite(BaseModel):
    type: CertificateType
    name: str = Field(min_length=2, max_length=120)
    layout: TemplateLayout = Field(default_factory=TemplateLayout)
    is_active: bool = True


class TemplateRead(BaseModel):
    id: int
    type: CertificateType
    name: str
    layout: TemplateLayout
    is_active: bool
    has_background: bool
    has_logo: bool
    has_signature: bool
    created_at: UTCDateTime
