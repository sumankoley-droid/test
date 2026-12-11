from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.api.deps import AdminUser, DbSession
from app.core.pagination import Page, Pagination
from app.modules.admin import platform_settings, service
from app.modules.admin.schemas import (
    DashboardStats,
    OptionalReason,
    ReasonRequest,
    SettingInfo,
    SettingsUpdate,
)
from app.modules.bookings import service as bookings_service
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.schemas import BookingRead
from app.modules.teachers.models import TeacherProfile, TeacherStatus
from app.modules.teachers.schemas import TeacherAdminView
from app.modules.users.models import User
from app.modules.users.schemas import UserRead

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(_: AdminUser, db: DbSession) -> DashboardStats:
    return service.dashboard_stats(db)


# --- Platform settings (commission, fee and attendance rules, GST) ---


def _setting_infos(values: dict) -> list[SettingInfo]:
    return [
        SettingInfo(
            key=key,
            value=values[key],
            default=d.default,
            kind=d.kind,
            label=d.label,
            group=d.group,
            minimum=d.minimum,
            maximum=d.maximum,
        )
        for key, d in platform_settings.DEFINITIONS.items()
    ]


@router.get("/settings", response_model=list[SettingInfo])
def get_settings(_: AdminUser, db: DbSession) -> list[SettingInfo]:
    return _setting_infos(platform_settings.all_settings(db))


@router.put("/settings", response_model=list[SettingInfo])
def update_settings(body: SettingsUpdate, admin: AdminUser, db: DbSession) -> list[SettingInfo]:
    return _setting_infos(platform_settings.update_settings(db, admin, body.values))


# --- Teachers ---


@router.get("/teachers", response_model=Page[TeacherAdminView])
def list_teachers(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: TeacherStatus | None = None,
    q: str | None = None,
) -> Page[TeacherAdminView]:
    items, total = service.list_teachers(db, page, status, q)
    return Page(
        items=[TeacherAdminView.model_validate(p) for p in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/teachers/{teacher_id}", response_model=TeacherAdminView)
def get_teacher(teacher_id: int, _: AdminUser, db: DbSession) -> TeacherProfile:
    return service.get_teacher(db, teacher_id)


@router.get("/teachers/{teacher_id}/documents/{document_id}", response_class=FileResponse)
def download_teacher_document(
    teacher_id: int, document_id: int, _: AdminUser, db: DbSession
) -> FileResponse:
    path, filename = service.teacher_document_path(db, teacher_id, document_id)
    return FileResponse(path, filename=filename, content_disposition_type="inline")


@router.post("/teachers/{teacher_id}/approve", response_model=TeacherAdminView)
def approve_teacher(teacher_id: int, _: AdminUser, db: DbSession) -> TeacherProfile:
    return service.approve_teacher(db, teacher_id)


@router.post("/teachers/{teacher_id}/reject", response_model=TeacherAdminView)
def reject_teacher(
    teacher_id: int, body: ReasonRequest, _: AdminUser, db: DbSession
) -> TeacherProfile:
    return service.reject_teacher(db, teacher_id, body.reason)


@router.post("/teachers/{teacher_id}/suspend", response_model=TeacherAdminView)
def suspend_teacher(
    teacher_id: int, body: ReasonRequest, admin: AdminUser, db: DbSession
) -> TeacherProfile:
    return service.suspend_teacher(db, admin, teacher_id, body.reason)


@router.post("/teachers/{teacher_id}/reinstate", response_model=TeacherAdminView)
def reinstate_teacher(teacher_id: int, _: AdminUser, db: DbSession) -> TeacherProfile:
    return service.reinstate_teacher(db, teacher_id)


# --- Students ---


@router.get("/students", response_model=Page[UserRead])
def list_students(
    _: AdminUser, db: DbSession, page: Pagination, q: str | None = None, blocked: bool | None = None
) -> Page[UserRead]:
    items, total = service.list_students(db, page, q, blocked)
    return Page(
        items=[UserRead.model_validate(u) for u in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.post("/students/{student_id}/block", response_model=UserRead)
def block_student(student_id: int, _: AdminUser, db: DbSession) -> User:
    return service.set_student_blocked(db, student_id, blocked=True)


@router.post("/students/{student_id}/unblock", response_model=UserRead)
def unblock_student(student_id: int, _: AdminUser, db: DbSession) -> User:
    return service.set_student_blocked(db, student_id, blocked=False)


# --- Bookings ---


@router.get("/bookings", response_model=Page[BookingRead])
def list_bookings(
    admin: AdminUser, db: DbSession, page: Pagination, status: BookingStatus | None = None
) -> Page[BookingRead]:
    items, total = service.list_bookings(db, page, status)
    return Page(
        items=[bookings_service.to_read(b, admin) for b in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.post("/bookings/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(
    booking_id: int, body: OptionalReason, admin: AdminUser, db: DbSession
) -> BookingRead:
    booking = bookings_service.cancel_by_admin(db, admin, booking_id, body.reason)
    return bookings_service.to_read(booking, admin)
