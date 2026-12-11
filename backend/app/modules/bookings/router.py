from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, StudentOrTeacher, StudentUser, TeacherUser
from app.core.pagination import Page, Pagination
from app.modules.bookings import service
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.schemas import (
    BookingAccept,
    BookingCancel,
    BookingCreate,
    BookingNote,
    BookingRead,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
def create_booking(body: BookingCreate, student: StudentUser, db: DbSession) -> BookingRead:
    return service.to_read(service.create_booking(db, student, body), student)


@router.get("", response_model=Page[BookingRead])
def list_my_bookings(
    user: StudentOrTeacher, db: DbSession, page: Pagination, status: BookingStatus | None = None
) -> Page[BookingRead]:
    """Students see their own bookings; teachers see requests made to them."""
    items, total = service.list_for_user(db, user, page, status)
    return Page(
        items=[service.to_read(b, user) for b in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/{booking_id}", response_model=BookingRead)
def get_booking(booking_id: int, user: CurrentUser, db: DbSession) -> BookingRead:
    return service.to_read(service.get_for_viewer(db, user, booking_id), user)


@router.post("/{booking_id}/accept", response_model=BookingRead)
def accept_booking(
    booking_id: int, body: BookingAccept, teacher: TeacherUser, db: DbSession
) -> BookingRead:
    """Accept with a fee plan (monthly by default): its fee from the profile is attached."""
    booking = service.accept(db, teacher, booking_id, body.note, body.fee_plan)
    return service.to_read(booking, teacher)


@router.post("/{booking_id}/reject", response_model=BookingRead)
def reject_booking(
    booking_id: int, body: BookingNote, teacher: TeacherUser, db: DbSession
) -> BookingRead:
    return service.to_read(service.reject(db, teacher, booking_id, body.note), teacher)


@router.post("/{booking_id}/complete", response_model=BookingRead)
def complete_booking(booking_id: int, teacher: TeacherUser, db: DbSession) -> BookingRead:
    return service.to_read(service.complete(db, teacher, booking_id), teacher)


@router.post("/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(
    booking_id: int, body: BookingCancel, student: StudentUser, db: DbSession
) -> BookingRead:
    return service.to_read(service.cancel_by_student(db, student, booking_id, body.reason), student)
