from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse, Response

from app.api.deps import AdminUser, CurrentUser, DbSession, StudentUser, TeacherUser, require_roles
from app.core.pagination import Page, Pagination
from app.core.pdf import pdf_response
from app.modules.certificates import service
from app.modules.certificates.models import CertificateStatus, CertificateType
from app.modules.certificates.schemas import (
    CertificateIssue,
    CertificateRead,
    RevokeRequest,
    SignatureStatus,
    TemplateRead,
    TemplateWrite,
    VerificationResult,
)
from app.modules.users.models import User, UserRole

TeacherOrAdmin = Annotated[User, Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))]

router = APIRouter(prefix="/certificates", tags=["certificates"])
admin_router = APIRouter(prefix="/admin/certificates", tags=["certificates"])
templates_router = APIRouter(prefix="/admin/certificate-templates", tags=["certificates"])


def _page(items: list, total: int, page: Pagination) -> Page[CertificateRead]:
    return Page(
        items=[service.to_read(c) for c in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


# --- Public verification (Section 15.6) ---


@router.get("/verify/{number}", response_model=VerificationResult)
def verify_certificate(number: str, db: DbSession) -> VerificationResult:
    """No login needed: schools and employers check a certificate by number or QR code."""
    return service.verify(db, number)


# --- Student ---


@router.get("/mine", response_model=Page[CertificateRead])
def my_certificates(student: StudentUser, db: DbSession, page: Pagination) -> Page[CertificateRead]:
    items, total = service.list_for_student(db, student, page)
    return _page(items, total, page)


# --- Teacher ---


@router.get("/issued", response_model=Page[CertificateRead])
def issued_by_me(teacher: TeacherUser, db: DbSession, page: Pagination) -> Page[CertificateRead]:
    """Certificates for this teacher's tuitions and tests, automatic or manual."""
    items, total = service.list_for_teacher(db, teacher, page)
    return _page(items, total, page)


@router.get("/teacher-signature", response_model=SignatureStatus)
def signature_status(teacher: TeacherUser, db: DbSession) -> SignatureStatus:
    return SignatureStatus(has_signature=service.has_signature(db, teacher))


@router.put("/teacher-signature", response_model=SignatureStatus)
def upload_signature(
    teacher: TeacherUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PNG or JPEG")],
) -> SignatureStatus:
    service.upload_signature(db, teacher, file)
    return SignatureStatus(has_signature=True)


@router.delete("/teacher-signature", status_code=status.HTTP_204_NO_CONTENT)
def remove_signature(teacher: TeacherUser, db: DbSession) -> None:
    service.remove_signature(db, teacher)


@router.get("/teacher-signature/image", response_class=FileResponse)
def signature_image(teacher: TeacherUser, db: DbSession) -> FileResponse:
    return FileResponse(service.signature_file(db, teacher))


# --- Teacher or admin ---


@router.post("", response_model=CertificateRead, status_code=status.HTTP_201_CREATED)
def issue_certificate(
    body: CertificateIssue, actor: TeacherOrAdmin, db: DbSession
) -> CertificateRead:
    """Manual issue: a teacher to their own students, the admin to any student."""
    return service.to_read(service.issue_manually(db, actor, body))


# --- Anyone the certificate belongs to ---


@router.get("/{certificate_id}/pdf", response_class=Response)
def certificate_pdf(certificate_id: int, user: CurrentUser, db: DbSession) -> Response:
    cert = service.get_for_viewer(db, user, certificate_id)
    return pdf_response(service.certificate_pdf(db, cert), f"certificate-{cert.number}")


# --- Admin ---


@admin_router.get("", response_model=Page[CertificateRead])
def all_certificates(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: CertificateStatus | None = None,
    type: CertificateType | None = None,  # noqa: A002 (query parameter name)
    q: str | None = None,
) -> Page[CertificateRead]:
    items, total = service.list_all(db, page, status=status, type_=type, q=q)
    return _page(items, total, page)


@admin_router.post("/{certificate_id}/revoke", response_model=CertificateRead)
def revoke_certificate(
    certificate_id: int, body: RevokeRequest, admin: AdminUser, db: DbSession
) -> CertificateRead:
    """Only the admin can revoke. The verification page then shows Revoked."""
    return service.to_read(service.revoke(db, admin, certificate_id, body.reason))


# --- Templates (admin) ---


@templates_router.get("", response_model=list[TemplateRead])
def list_templates(_: AdminUser, db: DbSession) -> list[TemplateRead]:
    return [service.to_template_read(t) for t in service.list_templates(db)]


@templates_router.post("", response_model=TemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(body: TemplateWrite, _: AdminUser, db: DbSession) -> TemplateRead:
    return service.to_template_read(service.create_template(db, body))


@templates_router.put("/{template_id}", response_model=TemplateRead)
def update_template(
    template_id: int, body: TemplateWrite, _: AdminUser, db: DbSession
) -> TemplateRead:
    return service.to_template_read(service.update_template(db, template_id, body))


@templates_router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: int, _: AdminUser, db: DbSession) -> None:
    service.delete_template(db, template_id)


@templates_router.put("/{template_id}/images/{kind}", response_model=TemplateRead)
def upload_template_image(
    template_id: int,
    kind: str,
    _: AdminUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PNG or JPEG")],
) -> TemplateRead:
    """kind: background, logo or signature (the authorised signatory)."""
    return service.to_template_read(service.upload_template_image(db, template_id, kind, file))


@templates_router.delete("/{template_id}/images/{kind}", response_model=TemplateRead)
def remove_template_image(template_id: int, kind: str, _: AdminUser, db: DbSession) -> TemplateRead:
    return service.to_template_read(service.remove_template_image(db, template_id, kind))


@templates_router.get("/{template_id}/images/{kind}", response_class=FileResponse)
def template_image(template_id: int, kind: str, _: AdminUser, db: DbSession) -> FileResponse:
    return FileResponse(service.template_image_file(db, template_id, kind))


@templates_router.get("/{template_id}/preview", response_class=Response)
def preview_template(template_id: int, _: AdminUser, db: DbSession) -> Response:
    """A sample certificate drawn with this template."""
    return pdf_response(
        service.template_preview_pdf(db, template_id), f"template-{template_id}-preview"
    )


# Every router of this module; app/api/router.py mounts them all.
routers = [router, admin_router, templates_router]
