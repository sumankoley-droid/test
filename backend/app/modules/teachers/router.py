from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from app.api.deps import DbSession, TeacherUser
from app.core.pagination import Page, Pagination
from app.modules.bookings import service as bookings_service
from app.modules.bookings.schemas import TeacherStudent
from app.modules.teachers import service
from app.modules.teachers.models import DocumentKind, TeacherDocument, TeacherProfile
from app.modules.teachers.schemas import (
    TeacherDocumentRead,
    TeacherOwnProfile,
    TeacherProfileUpdate,
    TeacherPublic,
    TeacherSearch,
)

router = APIRouter(prefix="/teachers", tags=["teachers"])


# --- The logged-in teacher's own profile (declared before /{teacher_id}) ---


@router.get("/me/profile", response_model=TeacherOwnProfile)
def my_profile(user: TeacherUser, db: DbSession) -> TeacherProfile:
    return service.get_profile_for_user(db, user)


@router.put("/me/profile", response_model=TeacherOwnProfile)
def update_my_profile(
    body: TeacherProfileUpdate, user: TeacherUser, db: DbSession
) -> TeacherProfile:
    return service.update_own_profile(db, user, body)


@router.post(
    "/me/documents", response_model=TeacherDocumentRead, status_code=status.HTTP_201_CREATED
)
def upload_document(
    user: TeacherUser,
    db: DbSession,
    kind: Annotated[DocumentKind, Form()],
    file: Annotated[UploadFile, File(description="PDF, PNG or JPEG")],
) -> TeacherDocument:
    return service.add_document(db, user, kind, file)


@router.get("/me/students", response_model=list[TeacherStudent])
def my_students(user: TeacherUser, db: DbSession) -> list[TeacherStudent]:
    """Students with an accepted or completed booking: who tests and classes can go to."""
    profile = service.get_profile_for_user(db, user)
    return [
        TeacherStudent(
            id=student.id,
            name=student.name,
            email=student.email,
            phone=student.phone,
            booking_id=booking.id,
            booking_status=booking.status,
            subject=booking.subject,
        )
        for student, booking in bookings_service.students_for_teacher(db, profile.id)
    ]


# --- Public ---


@router.get("", response_model=Page[TeacherPublic])
def search_teachers(
    filters: Annotated[TeacherSearch, Query()], db: DbSession, page: Pagination
) -> Page[TeacherPublic]:
    items, total = service.search(db, filters, page)
    return Page(
        items=[TeacherPublic.model_validate(p) for p in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/{teacher_id}", response_model=TeacherPublic)
def get_teacher(teacher_id: int, db: DbSession) -> TeacherProfile:
    return service.get_bookable_teacher(db, teacher_id)
