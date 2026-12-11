from pydantic import BaseModel, Field

from app.core.fields import ShortText


class StudentSummary(BaseModel):
    id: int
    name: str
    email: str


class BatchWrite(BaseModel):
    name: ShortText
    student_ids: list[int] = Field(default_factory=list, max_length=500)


class BatchRead(BaseModel):
    id: int
    name: str
    students: list[StudentSummary]


class Audience(BaseModel):
    """Who a test or class is for (Sections 6.1 and 14.3): everyone, chosen students, batches."""

    all_students: bool = False
    student_ids: list[int] = Field(default_factory=list, max_length=500)
    batch_ids: list[int] = Field(default_factory=list, max_length=50)
