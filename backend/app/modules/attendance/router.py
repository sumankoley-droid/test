from fastapi import APIRouter, status
from fastapi.responses import Response

from app.api.deps import (
    AdminUser,
    CurrentUser,
    DbSession,
    StudentOrTeacher,
    StudentUser,
    TeacherUser,
)
from app.core.pagination import Page, Pagination
from app.modules.attendance import service
from app.modules.attendance.models import LeaveStatus
from app.modules.attendance.schemas import (
    AdminExportKind,
    AdminOverview,
    AttendanceChangeRead,
    AttendanceSheet,
    ClassAttendanceRow,
    ExportKind,
    ImportResult,
    LeaveCreate,
    LeaveDecision,
    LeaveRead,
    MarkRequest,
    QrCodeRead,
    ScanRequest,
    ScanResult,
    StudentAttendanceRow,
    StudentReport,
)

router = APIRouter(prefix="/attendance", tags=["attendance"])
leave_router = APIRouter(prefix="/leave-requests", tags=["attendance"])
admin_router = APIRouter(prefix="/admin/attendance", tags=["attendance"])


# --- Students ---


@router.get("/me", response_model=StudentReport)
def my_attendance(student: StudentUser, db: DbSession, month: str | None = None) -> StudentReport:
    """Overall %, by teacher, monthly, and the classes of `month` (YYYY-MM) for the calendar."""
    return service.student_report(db, student, month)


@router.post("/scan", response_model=ScanResult)
def scan(body: ScanRequest, student: StudentUser, db: DbSession) -> ScanResult:
    """Mark attendance from the QR code shown in class."""
    return service.scan_qr(db, student, body.token)


# --- Teachers ---


@router.get("/teacher/students", response_model=list[StudentAttendanceRow])
def teacher_students(teacher: TeacherUser, db: DbSession) -> list[StudentAttendanceRow]:
    return service.teacher_students(db, teacher)


@router.get("/teacher/classes", response_model=Page[ClassAttendanceRow])
def teacher_classes(
    teacher: TeacherUser, db: DbSession, page: Pagination
) -> Page[ClassAttendanceRow]:
    items, total = service.teacher_classes(db, teacher, page)
    return Page(items=items, total=total, page=page.page, page_size=page.page_size)


@router.get("/teacher/export", response_class=Response)
def teacher_export(teacher: TeacherUser, db: DbSession, kind: ExportKind = "students") -> Response:
    """Excel: attendance by student, or by class."""
    return service.teacher_export(db, teacher, kind)


# --- One class (teacher or admin) ---


@router.get("/classes/{class_id}", response_model=AttendanceSheet)
def class_sheet(class_id: int, user: CurrentUser, db: DbSession) -> AttendanceSheet:
    return service.sheet(db, user, class_id)


@router.put("/classes/{class_id}", response_model=AttendanceSheet)
def mark_class(
    class_id: int, body: MarkRequest, user: CurrentUser, db: DbSession
) -> AttendanceSheet:
    """Teachers: from the start of class until the editing window closes. Admins: any time."""
    return service.mark(db, user, class_id, body)


@router.get("/classes/{class_id}/changes", response_model=list[AttendanceChangeRead])
def class_changes(class_id: int, user: CurrentUser, db: DbSession) -> list[AttendanceChangeRead]:
    return service.changes(db, user, class_id)


@router.get("/classes/{class_id}/qr", response_model=QrCodeRead)
def class_qr(class_id: int, teacher: TeacherUser, db: DbSession) -> QrCodeRead:
    """A QR code valid for 5 minutes; fetch a fresh one every minute while showing it."""
    return service.make_qr(db, teacher, class_id)


@router.post("/classes/{class_id}/import", response_model=ImportResult)
def import_attendance(class_id: int, user: CurrentUser, db: DbSession) -> ImportResult:
    """Mark invitees found in the Google Meet or Zoom participant report."""
    return service.import_from_platform(db, user, class_id)


# --- Leave requests ---


@leave_router.post("", response_model=LeaveRead, status_code=status.HTTP_201_CREATED)
def apply_for_leave(body: LeaveCreate, student: StudentUser, db: DbSession) -> LeaveRead:
    return service.leave_read(service.create_leave(db, student, body))


@leave_router.get("", response_model=Page[LeaveRead])
def list_leave_requests(
    user: StudentOrTeacher, db: DbSession, page: Pagination, status: LeaveStatus | None = None
) -> Page[LeaveRead]:
    """Students see their own requests; teachers see requests made to them."""
    items, total = service.list_leaves(db, user, page, status)
    return Page(
        items=[service.leave_read(leave) for leave in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@leave_router.post("/{leave_id}/approve", response_model=LeaveRead)
def approve_leave(
    leave_id: int, body: LeaveDecision, teacher: TeacherUser, db: DbSession
) -> LeaveRead:
    return service.leave_read(service.decide_leave(db, teacher, leave_id, True, body.note))


@leave_router.post("/{leave_id}/reject", response_model=LeaveRead)
def reject_leave(
    leave_id: int, body: LeaveDecision, teacher: TeacherUser, db: DbSession
) -> LeaveRead:
    return service.leave_read(service.decide_leave(db, teacher, leave_id, False, body.note))


@leave_router.post("/{leave_id}/cancel", response_model=LeaveRead)
def cancel_leave(leave_id: int, student: StudentUser, db: DbSession) -> LeaveRead:
    return service.leave_read(service.cancel_leave(db, student, leave_id))


# --- Admin ---


@admin_router.get("/overview", response_model=AdminOverview)
def admin_overview(_: AdminUser, db: DbSession) -> AdminOverview:
    return service.admin_overview(db)


@admin_router.get("/export", response_class=Response)
def admin_export(_: AdminUser, db: DbSession, kind: AdminExportKind = "students") -> Response:
    return service.admin_export(db, kind)


# Every router of this module; app/api/router.py mounts them all.
routers = [router, leave_router, admin_router]
