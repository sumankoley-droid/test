"""Admin finance views (Section 16.8) and the PDF documents: receipts (16.4), GST invoices
(16.8, optional) and payout statements (16.7)."""

from collections.abc import Iterator
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.config import settings
from app.core.exceptions import NotFound
from app.core.pagination import PageParams, paginate
from app.core.pdf import simple_document
from app.modules.admin.platform_settings import get_setting
from app.modules.payments.common import (
    check_period,
    format_inr,
    local_text,
    money,
    period_label,
    period_window_utc,
)
from app.modules.payments.models import (
    OFFLINE_GATEWAY,
    RECEIVED_STATUSES,
    FeeDue,
    FeeDueStatus,
    Payment,
    PaymentStatus,
    PayoutStatus,
    Refund,
    RefundStatus,
    TeacherBankDetail,
    TeacherPayout,
    VerificationStatus,
)
from app.modules.payments.schemas import FinanceSummary
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User

# ---------------------------------------------------------------------------- dashboard


def finance_summary(db: Session, month: str | None = None) -> FinanceSummary:
    """Revenue, commission, refunds and payouts (for one month when given), plus what is still
    owed right now."""

    def amount(stmt: Select[Any]) -> Decimal:
        return money(db.scalar(stmt))

    received = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.status.in_(RECEIVED_STATUSES)
    )
    count = select(func.count(Payment.id)).where(Payment.status.in_(RECEIVED_STATUSES))
    commission = select(func.coalesce(func.sum(Payment.commission_amount), 0)).where(
        Payment.status.in_(RECEIVED_STATUSES)
    )
    refunded = select(func.coalesce(func.sum(Refund.amount), 0)).where(
        Refund.status == RefundStatus.PROCESSED
    )
    reversed_commission = select(func.coalesce(func.sum(Refund.commission_reversed), 0)).where(
        Refund.status == RefundStatus.PROCESSED
    )
    paid_out = select(func.coalesce(func.sum(TeacherPayout.net_amount), 0)).where(
        TeacherPayout.status == PayoutStatus.PAID
    )
    open_total = func.coalesce(func.sum(FeeDue.amount + FeeDue.late_fee), 0)
    pending = select(open_total).where(FeeDue.status == FeeDueStatus.DUE)
    overdue = select(open_total).where(FeeDue.status == FeeDueStatus.OVERDUE)
    overdue_count = select(func.count(FeeDue.id)).where(FeeDue.status == FeeDueStatus.OVERDUE)

    if month:
        start, end = period_window_utc(check_period(month))
        received = received.where(Payment.paid_at >= start, Payment.paid_at < end)
        count = count.where(Payment.paid_at >= start, Payment.paid_at < end)
        commission = commission.where(Payment.paid_at >= start, Payment.paid_at < end)
        refunded = refunded.where(Refund.processed_at >= start, Refund.processed_at < end)
        reversed_commission = reversed_commission.where(
            Refund.processed_at >= start, Refund.processed_at < end
        )
        paid_out = paid_out.where(TeacherPayout.paid_at >= start, TeacherPayout.paid_at < end)
        pending = pending.where(FeeDue.period == month)
        overdue = overdue.where(FeeDue.period == month)
        overdue_count = overdue_count.where(FeeDue.period == month)

    online = amount(received.where(Payment.gateway != OFFLINE_GATEWAY))
    offline = amount(received.where(Payment.gateway == OFFLINE_GATEWAY))
    refunds = amount(refunded)
    return FinanceSummary(
        month=month,
        total_revenue=online + offline - refunds,
        online_revenue=online,
        offline_revenue=offline,
        refunded=refunds,
        commission_earned=amount(commission) - amount(reversed_commission),
        pending_dues=amount(pending),
        overdue_amount=amount(overdue),
        overdue_count=db.scalar(overdue_count) or 0,
        paid_out=amount(paid_out),
        payments_count=db.scalar(count) or 0,
        bank_details_to_verify=db.scalar(
            select(func.count(TeacherBankDetail.id)).where(
                TeacherBankDetail.verification_status == VerificationStatus.PENDING
            )
        )
        or 0,
        refunds_to_review=db.scalar(
            select(func.count(Refund.id)).where(Refund.status == RefundStatus.REQUESTED)
        )
        or 0,
    )


# ---------------------------------------------------------------------------- lists


def _payments_query(
    *,
    status: PaymentStatus | None = None,
    month: str | None = None,
    teacher_id: int | None = None,
    student_id: int | None = None,
    channel: str | None = None,
    q: str | None = None,
) -> Select[Any]:
    stmt = select(Payment)
    if status:
        stmt = stmt.where(Payment.status == status)
    else:
        stmt = stmt.where(Payment.status != PaymentStatus.CREATED)  # hide abandoned checkouts
    if month:
        start, end = period_window_utc(check_period(month))
        moment = func.coalesce(Payment.paid_at, Payment.created_at)
        stmt = stmt.where(moment >= start, moment < end)
    if teacher_id is not None or q:
        stmt = stmt.outerjoin(FeeDue, FeeDue.id == Payment.fee_due_id)
    if teacher_id is not None:
        stmt = stmt.where(FeeDue.teacher_profile_id == teacher_id)
    if student_id is not None:
        stmt = stmt.where(Payment.student_id == student_id)
    if channel == "online":
        stmt = stmt.where(Payment.gateway != OFFLINE_GATEWAY)
    elif channel == "offline":
        stmt = stmt.where(Payment.gateway == OFFLINE_GATEWAY)
    if q:
        # Student name or email, or teacher name.
        term = q.strip()
        student, teacher_user = aliased(User), aliased(User)
        stmt = (
            stmt.join(student, student.id == Payment.student_id)
            .outerjoin(TeacherProfile, TeacherProfile.id == FeeDue.teacher_profile_id)
            .outerjoin(teacher_user, teacher_user.id == TeacherProfile.user_id)
            .where(
                or_(
                    student.name.contains(term, autoescape=True),
                    student.email.contains(term, autoescape=True),
                    teacher_user.name.contains(term, autoescape=True),
                )
            )
        )
    return stmt.order_by(Payment.id.desc())


def list_payments(db: Session, params: PageParams, **filters: Any) -> tuple[list[Payment], int]:
    return paginate(db, _payments_query(**filters), params)


EXPORT_HEADERS = (
    "Receipt",
    "Paid at",
    "Student",
    "Teacher",
    "For",
    "Amount (INR)",
    "Refunded (INR)",
    "Commission (INR)",
    "Channel",
    "Method",
    "Status",
    "Transaction ID",
    "GST invoice",
)


def export_rows(db: Session, **filters: Any) -> Iterator[list[Any]]:
    for payment in db.scalars(_payments_query(**filters).limit(20000)):
        due = payment.fee_due
        yield [
            payment.receipt_number or "",
            local_text(payment.paid_at) if payment.paid_at else "",
            payment.student.name,
            due.teacher_profile.name if due else "",
            due.description if due else "",
            payment.amount,
            payment.refunded_amount,
            payment.commission_amount,
            "offline" if payment.is_offline else payment.gateway,
            payment.method.value if payment.method else "",
            payment.status.value,
            payment.gateway_payment_id or "",
            payment.invoice_number or "",
        ]


def list_dues(
    db: Session,
    params: PageParams,
    *,
    status: FeeDueStatus | None = None,
    month: str | None = None,
    teacher_id: int | None = None,
    q: str | None = None,
) -> tuple[list[FeeDue], int]:
    stmt = select(FeeDue)
    if status:
        stmt = stmt.where(FeeDue.status == status)
    if month:
        stmt = stmt.where(FeeDue.period == check_period(month))
    if teacher_id is not None:
        stmt = stmt.where(FeeDue.teacher_profile_id == teacher_id)
    if q:
        term = q.strip()
        stmt = stmt.join(User, User.id == FeeDue.student_id).where(
            or_(
                User.name.contains(term, autoescape=True),
                User.email.contains(term, autoescape=True),
            )
        )
    return paginate(db, stmt.order_by(FeeDue.due_date.asc(), FeeDue.id.asc()), params)


def list_refunds(
    db: Session, params: PageParams, status: RefundStatus | None = None
) -> tuple[list[Refund], int]:
    stmt = select(Refund)
    if status:
        stmt = stmt.where(Refund.status == status)
    return paginate(db, stmt.order_by(Refund.id.desc()), params)


# ---------------------------------------------------------------------------- documents

_RS = "Rs. "


def _method_label(payment: Payment) -> str:
    method = payment.method.value.replace("_", " ") if payment.method else None
    if payment.is_offline:
        return f"{(method or 'offline').capitalize()}, recorded by the teacher"
    if payment.gateway == "fake":
        return "Test payment (development, no money moved)"
    return f"Online ({method})" if method else "Online"


def receipt_pdf(payment: Payment) -> bytes:
    if not payment.receipt_number:
        raise NotFound("There is no receipt for this payment")
    due = payment.fee_due
    details = [
        ("Receipt number", payment.receipt_number),
        ("Date", local_text(payment.paid_at)),
        ("Received from", payment.student.name),
        ("Teacher", due.teacher_profile.name if due else "-"),
        ("For", due.description if due else "-"),
        ("Fee period", period_label(due.period) if due else "-"),
        ("Amount paid", format_inr(payment.amount, _RS)),
        ("Payment method", _method_label(payment)),
        ("Transaction ID", payment.gateway_payment_id or "-"),
        ("Status", payment.status.value.replace("_", " ").capitalize()),
    ]
    if payment.refunded_amount:
        details.append(("Refunded", format_inr(payment.refunded_amount, _RS)))
    notes = ["This receipt was generated electronically and needs no signature."]
    if payment.invoice_number:
        notes.append(f"Tax invoice: {payment.invoice_number}")
    if payment.note:
        notes.append(payment.note)
    return simple_document(
        "Payment receipt",
        subtitle=f"Receipt {payment.receipt_number}",
        details=details,
        notes=notes,
    )


def invoice_pdf(db: Session, payment: Payment) -> bytes:
    if not payment.invoice_number or payment.gst_amount is None:
        raise NotFound("There is no tax invoice for this payment")
    due = payment.fee_due
    taxable = payment.amount - payment.gst_amount
    rate = f"{payment.gst_rate:g}%" if payment.gst_rate is not None else ""
    details = [
        ("Invoice number", payment.invoice_number),
        ("Invoice date", local_text(payment.paid_at, with_time=False)),
        ("Supplier", get_setting(db, "gst.legal_name") or settings.platform_name),
        ("GSTIN", get_setting(db, "gst.gstin") or "-"),
        ("Address", get_setting(db, "gst.address") or "-"),
        ("Billed to", payment.student.name),
        ("Receipt", payment.receipt_number or "-"),
    ]
    table = (
        ("Description", "Taxable value", f"GST {rate}", "Total"),
        [
            [
                due.description if due else "Tuition fee",
                format_inr(taxable, _RS),
                format_inr(payment.gst_amount, _RS),
                format_inr(payment.amount, _RS),
            ]
        ],
    )
    return simple_document(
        "Tax invoice",
        subtitle=f"Invoice {payment.invoice_number}",
        details=details,
        table=table,
        notes=["Amounts are in Indian rupees and include GST."],
    )


def statement_pdf(payout: TeacherPayout, payments: list[Payment], refunds: list[Refund]) -> bytes:
    rows = []
    for payment in payments:
        due = payment.fee_due
        rows.append(
            [
                local_text(payment.paid_at, with_time=False),
                f"{payment.receipt_number} {payment.student.name}: "
                f"{due.description if due else 'fee'}",
                format_inr(payment.amount, _RS),
                "You (offline)" if payment.is_offline else "Platform",
                format_inr(payment.commission_amount, _RS),
            ]
        )
    for refund in refunds:
        rows.append(
            [
                local_text(refund.processed_at, with_time=False),
                f"Refund on {refund.payment.receipt_number}",
                format_inr(-refund.amount, _RS),
                "You (offline)" if refund.payment.is_offline else "Platform",
                format_inr(-refund.commission_reversed, _RS),
            ]
        )
    details = [
        ("Teacher", payout.teacher_profile.name),
        ("Period", f"{payout.period_start:%d %b %Y} to {payout.period_end:%d %b %Y}"),
        ("Fees collected", format_inr(payout.gross_amount, _RS)),
        ("Platform commission", format_inr(payout.commission_amount, _RS)),
        ("Already received by you (offline)", format_inr(payout.offline_amount, _RS)),
        ("Payout amount", format_inr(payout.net_amount, _RS)),
        ("Status", payout.status.value.capitalize()),
        ("Bank reference", payout.payout_reference or "-"),
        ("Paid on", local_text(payout.paid_at) if payout.paid_at else "-"),
    ]
    return simple_document(
        "Payout statement",
        subtitle=f"Payout {payout.id}",
        details=details,
        table=(("Date", "Item", "Amount", "Received by", "Commission"), rows) if rows else None,
        notes=["Payout amount = fees collected - commission - money you already received offline."],
    )
