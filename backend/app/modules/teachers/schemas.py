from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.core.fields import ShortText, UTCDateTime
from app.modules.teachers.models import DocumentKind, TeacherStatus, TeachingMode
from app.modules.users.schemas import UserRead


def _subject_names(value: object) -> object:
    """Accept TeacherSubject rows (from the ORM) or plain strings."""
    if isinstance(value, list):
        return [getattr(item, "subject", item) for item in value]
    return value


SubjectList = Annotated[list[str], BeforeValidator(_subject_names)]


class TeacherProfileUpdate(BaseModel):
    """The teaching details from Section 3. Sent whole (PUT)."""

    subjects: list[ShortText] = Field(min_length=1, max_length=15)
    classes: list[ShortText] = Field(default_factory=list, max_length=20)
    qualification: str = Field(min_length=2, max_length=255)
    experience_years: int = Field(ge=0, le=60)
    monthly_fee: Decimal = Field(ge=0, le=1_000_000, decimal_places=2)
    one_time_fee: Decimal | None = Field(default=None, ge=0, le=1_000_000, decimal_places=2)
    per_class_fee: Decimal | None = Field(default=None, ge=0, le=1_000_000, decimal_places=2)
    mode: TeachingMode
    city: ShortText
    area: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=3000)


class TeacherDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: DocumentKind
    original_name: str
    created_at: UTCDateTime


class TeacherPublic(BaseModel):
    """What students and visitors see. No email or phone (Section 4)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    subjects: SubjectList
    classes: list[str]
    qualification: str | None
    experience_years: int | None
    monthly_fee: Decimal | None
    one_time_fee: Decimal | None
    per_class_fee: Decimal | None
    mode: TeachingMode | None
    city: str | None
    area: str | None
    bio: str | None
    rating_avg: Decimal
    rating_count: int


class TeacherOwnProfile(TeacherPublic):
    status: TeacherStatus
    admin_note: str | None
    reviewed_at: UTCDateTime | None
    is_profile_complete: bool
    documents: list[TeacherDocumentRead]


class TeacherAdminView(TeacherOwnProfile):
    user: UserRead
    created_at: UTCDateTime


class TeacherSearch(BaseModel):
    subject: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    mode: TeachingMode | None = None
    min_fee: Decimal | None = Field(default=None, ge=0)
    max_fee: Decimal | None = Field(default=None, ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    q: str | None = Field(default=None, max_length=100)
    sort: Literal["rating", "fee_low", "fee_high", "newest"] = "rating"
