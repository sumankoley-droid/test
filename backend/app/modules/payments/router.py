from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.api.deps import (
    AdminUser,
    CurrentUser,
    DbSession,
    StudentOrTeacher,
    StudentUser,
    TeacherUser,
)
from app.core.excel import xlsx_response
from app.core.pagination import Page, Pagination
from app.core.pdf import pdf_response
from app.modules.payments import payouts, reports, service
from app.modules.payments.models import (
    FeeDueStatus,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    VerificationStatus,
)
from app.modules.payments.schemas import (
    BankDetailsAdminRead,
    BankDetailsRead,
    BankDetailsWrite,
    CheckoutOrder,
    CheckoutResult,
    Earnings,
    FeeDueRead,
    FinanceSummary,
    OfflinePaymentCreate,
    PaymentConfig,
    PaymentFailure,
    PaymentRead,
    PayoutCreate,
    PayoutPaid,
    PayoutRead,
    PendingPayout,
    ReasonBody,
    RefundCreate,
    RefundRead,
)

router = APIRouter(prefix="/fees", tags=["fees and payments"])
admin_router = APIRouter(prefix="/admin/finance", tags=["admin finance"])

Month = Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-12"])]


def _page(items: list, total: int, page: Pagination) -> dict:
    return {"items": items, "total": total, "page": page.page, "page_size": page.page_size}


# ---------------------------------------------------------------------------- students & teachers


@router.get("/config", response_model=PaymentConfig)
def payment_config(_: CurrentUser) -> PaymentConfig:
    """Which gateway the checkout should use."""
    return service.payment_config()


@router.get("/dues", response_model=Page[FeeDueRead])
def list_dues(
    user: StudentOrTeacher, db: DbSession, page: Pagination, status: FeeDueStatus | None = None
) -> Page[FeeDueRead]:
    """Students see their own fees; teachers see their students' fees."""
    items, total = service.list_dues_for_user(db, user, page, status)
    return Page(**_page(service.dues_to_read(db, items), total, page))


@router.post("/dues/{due_id}/pay", response_model=CheckoutOrder)
def pay_due(due_id: int, student: StudentUser, db: DbSession) -> CheckoutOrder:
    """Pay Now: creates a gateway order for the browser's checkout."""
    return service.start_payment(db, student, due_id)


@router.post("/dues/{due_id}/offline-payment", response_model=PaymentRead, status_code=201)
def record_offline_payment(
    due_id: int, body: OfflinePaymentCreate, teacher: TeacherUser, db: DbSession
) -> PaymentRead:
    """The teacher received cash or a bank transfer directly."""
    return service.payment_to_read(service.record_offline_payment(db, teacher, due_id, body))


@router.get("/payments", response_model=Page[PaymentRead])
def list_payments(user: StudentOrTeacher, db: DbSession, page: Pagination) -> Page[PaymentRead]:
    items, total = service.list_payments_for_user(db, user, page)
    return Page(**_page([service.payment_to_read(p) for p in items], total, page))


@router.post("/payments/verify", response_model=PaymentRead)
def verify_payment(body: CheckoutResult, student: StudentUser, db: DbSession) -> PaymentRead:
    """Called by the browser after a successful checkout; verified here before marking paid."""
    return service.payment_to_read(service.confirm_checkout(db, student, body))


@router.post("/payments/webhook")
async def payment_webhook(
    request: Request,
    db: DbSession,
    x_razorpay_signature: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    """Razorpay webhook (payment.captured, payment.failed, refund.processed, refund.failed).
    Authenticated by its signature, not by a login."""
    body = await request.body()
    result = await run_in_threadpool(service.handle_webhook, db, body, x_razorpay_signature)
    return {"status": result}


@router.post("/payments/{payment_id}/failed", response_model=PaymentRead)
def report_failed_payment(
    payment_id: int, body: PaymentFailure, student: StudentUser, db: DbSession
) -> PaymentRead:
    return service.payment_to_read(service.report_failure(db, student, payment_id, body.reason))


@router.get("/payments/{payment_id}/receipt", response_class=Response)
def payment_receipt(payment_id: int, user: CurrentUser, db: DbSession) -> Response:
    payment = service.get_payment_for_viewer(db, user, payment_id)
    return pdf_response(
        reports.receipt_pdf(payment), f"receipt-{payment.receipt_number or payment.id}"
    )


@router.get("/payments/{payment_id}/invoice", response_class=Response)
def payment_invoice(payment_id: int, user: CurrentUser, db: DbSession) -> Response:
    payment = service.get_payment_for_viewer(db, user, payment_id)
    return pdf_response(
        reports.invoice_pdf(db, payment), f"invoice-{payment.invoice_number or payment.id}"
    )


@router.get("/earnings", response_model=Earnings)
def my_earnings(teacher: TeacherUser, db: DbSession) -> Earnings:
    return payouts.earnings(db, teacher)


@router.get("/bank-details", response_model=BankDetailsRead | None)
def my_bank_details(teacher: TeacherUser, db: DbSession) -> BankDetailsRead | None:
    return payouts.get_bank_details(db, teacher)


@router.put("/bank-details", response_model=BankDetailsRead)
def save_bank_details(
    body: BankDetailsWrite, teacher: TeacherUser, db: DbSession
) -> BankDetailsRead:
    return payouts.save_bank_details(db, teacher, body)


@router.get("/payouts", response_model=Page[PayoutRead])
def my_payouts(teacher: TeacherUser, db: DbSession, page: Pagination) -> Page[PayoutRead]:
    items, total = payouts.list_my_payouts(db, teacher, page)
    return Page(**_page([payouts.payout_to_read(p) for p in items], total, page))


@router.get("/payouts/{payout_id}/statement", response_class=Response)
def payout_statement(payout_id: int, user: CurrentUser, db: DbSession) -> Response:
    payout = payouts.get_payout_for_viewer(db, user, payout_id)
    return pdf_response(
        reports.statement_pdf(payout, *payouts.payout_items(db, payout)), f"payout-{payout.id}"
    )


# ---------------------------------------------------------------------------- admin finance

Channel = Literal["online", "offline"]


@admin_router.get("/summary", response_model=FinanceSummary)
def finance_summary(_: AdminUser, db: DbSession, month: Month = None) -> FinanceSummary:
    return reports.finance_summary(db, month)


@admin_router.get("/payments", response_model=Page[PaymentRead])
def admin_payments(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: PaymentStatus | None = None,
    month: Month = None,
    teacher_id: int | None = None,
    student_id: int | None = None,
    channel: Channel | None = None,
    q: str | None = Query(default=None, max_length=100),
) -> Page[PaymentRead]:
    items, total = reports.list_payments(
        db,
        page,
        status=status,
        month=month,
        teacher_id=teacher_id,
        student_id=student_id,
        channel=channel,
        q=q,
    )
    return Page(**_page([service.payment_to_read(p) for p in items], total, page))


@admin_router.get("/payments/export", response_class=Response)
def export_payments(
    _: AdminUser,
    db: DbSession,
    status: PaymentStatus | None = None,
    month: Month = None,
    teacher_id: int | None = None,
    student_id: int | None = None,
    channel: Channel | None = None,
    q: str | None = Query(default=None, max_length=100),
) -> Response:
    """Excel export for accounting."""
    rows = reports.export_rows(
        db,
        status=status,
        month=month,
        teacher_id=teacher_id,
        student_id=student_id,
        channel=channel,
        q=q,
    )
    return xlsx_response(f"payments-{month or 'all'}", reports.EXPORT_HEADERS, rows)


@admin_router.post("/payments/{payment_id}/refund", response_model=RefundRead, status_code=201)
def refund_payment(
    payment_id: int, body: RefundCreate, admin: AdminUser, db: DbSession
) -> RefundRead:
    return service.refund_to_read(service.refund_payment(db, admin, payment_id, body))


@admin_router.get("/dues", response_model=Page[FeeDueRead])
def admin_dues(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: FeeDueStatus | None = None,
    month: Month = None,
    teacher_id: int | None = None,
    q: str | None = None,
) -> Page[FeeDueRead]:
    items, total = reports.list_dues(
        db, page, status=status, month=month, teacher_id=teacher_id, q=q
    )
    return Page(**_page(service.dues_to_read(db, items), total, page))


@admin_router.get("/refunds", response_model=Page[RefundRead])
def admin_refunds(
    _: AdminUser, db: DbSession, page: Pagination, status: RefundStatus | None = None
) -> Page[RefundRead]:
    items, total = reports.list_refunds(db, page, status)
    return Page(**_page([service.refund_to_read(r) for r in items], total, page))


@admin_router.post("/refunds/{refund_id}/process", response_model=RefundRead)
def process_refund(refund_id: int, _: AdminUser, db: DbSession) -> RefundRead:
    return service.refund_to_read(service.process_refund_request(db, refund_id))


@admin_router.post("/refunds/{refund_id}/reject", response_model=RefundRead)
def reject_refund(refund_id: int, body: ReasonBody, _: AdminUser, db: DbSession) -> RefundRead:
    return service.refund_to_read(service.reject_refund(db, refund_id, body.reason))


@admin_router.get("/payouts", response_model=Page[PayoutRead])
def admin_payouts(
    _: AdminUser,
    db: DbSession,
    page: Pagination,
    status: PayoutStatus | None = None,
    teacher_id: int | None = None,
) -> Page[PayoutRead]:
    items, total = payouts.list_payouts(db, page, teacher_profile_id=teacher_id, status=status)
    return Page(**_page([payouts.payout_to_read(p) for p in items], total, page))


@admin_router.get("/payouts/pending", response_model=list[PendingPayout])
def pending_payouts(_: AdminUser, db: DbSession) -> list[PendingPayout]:
    """Per teacher: what a payout created now would contain."""
    return payouts.pending_payouts(db)


@admin_router.post("/payouts", response_model=PayoutRead, status_code=201)
def create_payout(body: PayoutCreate, admin: AdminUser, db: DbSession) -> PayoutRead:
    return payouts.payout_to_read(payouts.create_payout(db, admin, body))


@admin_router.post("/payouts/{payout_id}/mark-paid", response_model=PayoutRead)
def mark_payout_paid(payout_id: int, body: PayoutPaid, _: AdminUser, db: DbSession) -> PayoutRead:
    return payouts.payout_to_read(payouts.mark_payout_paid(db, payout_id, body.reference))


@admin_router.post("/payouts/{payout_id}/cancel", response_model=PayoutRead)
def cancel_payout(payout_id: int, body: ReasonBody, _: AdminUser, db: DbSession) -> PayoutRead:
    return payouts.payout_to_read(payouts.cancel_payout(db, payout_id, body.reason))


@admin_router.get("/bank-details", response_model=list[BankDetailsAdminRead])
def admin_bank_details(
    _: AdminUser, db: DbSession, status: VerificationStatus | None = None
) -> list[BankDetailsAdminRead]:
    return [payouts.bank_to_admin_read(d) for d in payouts.list_bank_details(db, status)]


@admin_router.post("/bank-details/{detail_id}/verify", response_model=BankDetailsAdminRead)
def verify_bank_details(detail_id: int, _: AdminUser, db: DbSession) -> BankDetailsAdminRead:
    return payouts.bank_to_admin_read(payouts.review_bank_details(db, detail_id, approve=True))


@admin_router.post("/bank-details/{detail_id}/reject", response_model=BankDetailsAdminRead)
def reject_bank_details(
    detail_id: int, body: ReasonBody, _: AdminUser, db: DbSession
) -> BankDetailsAdminRead:
    detail = payouts.review_bank_details(db, detail_id, approve=False, reason=body.reason)
    return payouts.bank_to_admin_read(detail)


# Every router of this module; app/api/router.py mounts them all.
routers = [router, admin_router]
