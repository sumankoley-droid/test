from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import (
    AdminUser,
    CurrentUser,
    DbSession,
    StudentOrTeacher,
    StudentUser,
    TeacherUser,
)
from app.core.pagination import Page, Pagination
from app.modules.attendance import service as attendance_service
from app.modules.batches.schemas import Audience
from app.modules.classes import service
from app.modules.classes.models import ClassStatus
from app.modules.classes.schemas import (
    CancelRequest,
    ClassCreate,
    ClassDetail,
    ClassSummary,
    ClassUpdate,
    ClassView,
    JoinInfo,
    MaterialLinkCreate,
    MaterialRead,
    RecordingUpdate,
    RescheduleRequest,
)

router = APIRouter(prefix="/classes", tags=["classes"])
admin_router = APIRouter(prefix="/admin/classes", tags=["classes"])


def _material(material) -> MaterialRead:  # noqa: ANN001
    return MaterialRead(
        id=material.id,
        title=material.title,
        url=material.url,
        has_file=bool(material.file_path),
        original_name=material.original_name,
        created_at=material.created_at,
    )


@router.post("", response_model=list[ClassSummary], status_code=status.HTTP_201_CREATED)
def schedule_class(body: ClassCreate, teacher: TeacherUser, db: DbSession) -> list[ClassSummary]:
    """Schedule a class, or a recurring series (one entry per class)."""
    return service.summaries(db, service.schedule(db, teacher, body), teacher)


@router.get("", response_model=Page[ClassSummary])
def list_my_classes(
    user: StudentOrTeacher, db: DbSession, page: Pagination, view: ClassView = "upcoming"
) -> Page[ClassSummary]:
    """Teachers see their classes; students see the classes they are invited to."""
    items, total = service.list_classes(db, user, view, page)
    return Page(
        items=service.summaries(db, items, user),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/calendar", response_model=list[ClassSummary])
def calendar(user: StudentOrTeacher, db: DbSession, start: date, end: date) -> list[ClassSummary]:
    """Classes between two calendar dates (platform time zone), at most 62 days."""
    return service.summaries(db, service.calendar(db, user, start, end), user)


@router.get("/{class_id}", response_model=ClassDetail)
def get_class(class_id: int, user: CurrentUser, db: DbSession) -> ClassDetail:
    return service.detail(db, service.get_class_for_viewer(db, user, class_id), user)


@router.put("/{class_id}", response_model=ClassDetail)
def update_class(
    class_id: int, body: ClassUpdate, teacher: TeacherUser, db: DbSession
) -> ClassDetail:
    return service.detail(db, service.update_class(db, teacher, class_id, body), teacher)


@router.put("/{class_id}/invitees", response_model=ClassDetail)
def set_invitees(class_id: int, body: Audience, teacher: TeacherUser, db: DbSession) -> ClassDetail:
    return service.detail(db, service.set_invitees(db, teacher, class_id, body), teacher)


@router.post("/{class_id}/reschedule", response_model=ClassDetail)
def reschedule(
    class_id: int, body: RescheduleRequest, teacher: TeacherUser, db: DbSession
) -> ClassDetail:
    return service.detail(db, service.reschedule(db, teacher, class_id, body), teacher)


@router.post("/{class_id}/cancel", response_model=ClassDetail)
def cancel(class_id: int, body: CancelRequest, teacher: TeacherUser, db: DbSession) -> ClassDetail:
    cls = service.cancel(db, teacher, class_id, body.reason, body.whole_series)
    return service.detail(db, cls, teacher)


@router.put("/{class_id}/recording", response_model=ClassDetail)
def set_recording(
    class_id: int, body: RecordingUpdate, teacher: TeacherUser, db: DbSession
) -> ClassDetail:
    cls = service.set_recording(db, teacher, class_id, body.recording_url)
    return service.detail(db, cls, teacher)


@router.post(
    "/{class_id}/materials/link", response_model=MaterialRead, status_code=status.HTTP_201_CREATED
)
def add_material_link(
    class_id: int, body: MaterialLinkCreate, teacher: TeacherUser, db: DbSession
) -> MaterialRead:
    return _material(service.add_material_link(db, teacher, class_id, body))


@router.post(
    "/{class_id}/materials/file", response_model=MaterialRead, status_code=status.HTTP_201_CREATED
)
def add_material_file(
    class_id: int,
    teacher: TeacherUser,
    db: DbSession,
    title: Annotated[str, Form(max_length=200)],
    file: Annotated[UploadFile, File(description="PDF, PNG or JPEG")],
) -> MaterialRead:
    return _material(service.add_material_file(db, teacher, class_id, title, file))


@router.delete("/{class_id}/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(class_id: int, material_id: int, teacher: TeacherUser, db: DbSession) -> None:
    service.delete_material(db, teacher, class_id, material_id)


@router.get("/{class_id}/materials/{material_id}/file", response_class=FileResponse)
def download_material(
    class_id: int, material_id: int, user: CurrentUser, db: DbSession
) -> FileResponse:
    path, filename = service.material_file(db, user, class_id, material_id)
    return FileResponse(path, filename=filename, content_disposition_type="inline")


@router.post("/{class_id}/join", response_model=JoinInfo)
def join_class(class_id: int, student: StudentUser, db: DbSession) -> JoinInfo:
    """Returns the meeting link (only inside the join window) and records attendance."""
    return attendance_service.join_class(db, student, class_id)


@admin_router.get("", response_model=Page[ClassSummary])
def admin_list_classes(
    admin: AdminUser,
    db: DbSession,
    page: Pagination,
    status: ClassStatus | None = None,
    teacher_id: int | None = None,
    q: str | None = None,
) -> Page[ClassSummary]:
    items, total = service.admin_list(db, page, status, teacher_id, q)
    return Page(
        items=service.summaries(db, items, admin),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


# Every router of this module; app/api/router.py mounts them all.
routers = [router, admin_router]
