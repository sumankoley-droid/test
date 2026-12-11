"""Fee dues, payments and refunds (Sections 16.2–16.6 and 16.9).

Due status:      due -> paid,  due -> overdue -> paid
Payment status:  created -> paid | failed (a failed attempt can be retried: a new payment)
                 paid -> partially_refunded -> refunded (by the admin)
"""

import json
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.clock import local_today, utcnow
from app.core.config import settings
from app.core.exceptions import Conflict, NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.modules.admin.platform_settings import get_setting
from app.modules.attendance.models import AttendanceRecord, AttendanceStatus
from app.modules.bookings.models import Booking, BookingStatus, FeePlan
from app.modules.classes.models import LiveClass
from app.modules.notifications.service import notify
from app.modules.payments.common import (
    add_ledger,
    admin_user_ids,
    day_start_utc,
    format_inr,
    local_date,
    money,
    period_bounds,
    period_label,
    period_of,
    previous_period,
)
from app.modules.payments.gateway import active_gateway, gateway_for, to_paise
from app.modules.payments.models import (
    OFFLINE_GATEWAY,
    OPEN_DUE_STATUSES,
    RECEIVED_STATUSES,
    FeeDue,
    FeeDueStatus,
    LedgerEntryType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Refund,
    RefundStatus,
)
from app.modules.payments.schemas import (
    CheckoutOrder,
    CheckoutPrefill,
    CheckoutResult,
    FeeDueRead,
    OfflinePaymentCreate,
    PaymentConfig,
    PaymentRead,
    RefundCreate,
    RefundRead,
)
from app.modules.teachers import service as teachers_service
from app.modules.users.models import User, UserRole

logger = logging.getLogger(__name__)

# Razorpay's payment methods that map onto ours.
_GATEWAY_METHODS = {m.value: m for m in PaymentMethod}

# ---------------------------------------------------------------------------- reads


def due_to_read(due: FeeDue, payment_id: int | None = None) -> FeeDueRead:
    return FeeDueRead(
        id=due.id,
        booking_id=due.booking_id,
        student_id=due.student_id,
        student_name=due.student.name,
        teacher_id=due.teacher_profile_id,
        teacher_name=due.teacher_profile.name,
        subject=due.booking.subject,
        period=due.period,
        period_label=period_label(due.period),
        description=due.description,
        fee_plan=due.fee_plan,
        classes_count=due.classes_count,
        amount=due.amount,
        late_fee=due.late_fee,
        total=due.total,
        due_date=due.due_date,
        status=due.status,
        paid_at=due.paid_at,
        payment_id=payment_id,
    )


def dues_to_read(db: Session, dues: list[FeeDue]) -> list[FeeDueRead]:
    """With the ID of the payment that settled each paid due (one query for the page)."""
    ids = [d.id for d in dues if d.status == FeeDueStatus.PAID]
    settled: dict[int, int] = {}
    if ids:
        rows = db.execute(
            select(Payment.fee_due_id, Payment.id).where(
                Payment.fee_due_id.in_(ids),
                Payment.status.in_(RECEIVED_STATUSES),
                Payment.teacher_profile_id.is_not(None),  # not a duplicate held for refund
            )
        )
        settled = {due_id: payment_id for due_id, payment_id in rows}
    return [due_to_read(d, settled.get(d.id)) for d in dues]


def payment_to_read(payment: Payment) -> PaymentRead:
    due = payment.fee_due
    return PaymentRead(
        id=payment.id,
        fee_due_id=payment.fee_due_id,
        student_id=payment.student_id,
        student_name=payment.student.name,
        teacher_id=due.teacher_profile_id if due else payment.teacher_profile_id,
        teacher_name=due.teacher_profile.name if due else None,
        description=due.description if due else None,
        period_label=period_label(due.period) if due else None,
        amount=payment.amount,
        refunded_amount=payment.refunded_amount,
        commission_amount=payment.commission_amount,
        gateway=payment.gateway,
        method=payment.method,
        status=payment.status,
        receipt_number=payment.receipt_number,
        invoice_number=payment.invoice_number,
        gateway_payment_id=payment.gateway_payment_id,
        failure_reason=payment.failure_reason,
        note=payment.note,
        paid_at=payment.paid_at,
        created_at=payment.created_at,
    )


def refund_to_read(refund: Refund) -> RefundRead:
    payment = refund.payment
    due = payment.fee_due
    return RefundRead(
        id=refund.id,
        payment_id=payment.id,
        receipt_number=payment.receipt_number,
        student_name=payment.student.name,
        teacher_name=due.teacher_profile.name if due else None,
        gateway=payment.gateway,
        amount=refund.amount,
        reason=refund.reason,
        status=refund.status,
        gateway_refund_id=refund.gateway_refund_id,
        note=refund.note,
        processed_at=refund.processed_at,
        created_at=refund.created_at,
    )


# ---------------------------------------------------------------------------- dues


def on_booking_accepted(db: Session, booking: Booking) -> None:
    """Runs inside the transaction that accepts a booking. A one-time fee is due at once;
    monthly and per-class dues come from the monthly job (create_monthly_dues)."""
    if booking.fee_plan == FeePlan.ONE_TIME and booking.fee_amount is not None:
        today = local_today()
        create_due(
            db,
            booking,
            period=period_of(today),
            amount=booking.fee_amount,
            description=f"{booking.subject} tuition, one-time fee",
            today=today,
        )


def create_due(
    db: Session,
    booking: Booking,
    *,
    period: str,
    amount: Decimal,
    description: str,
    today: date,
    classes_count: int | None = None,
) -> FeeDue | None:
    """Create the due for one booking and period, unless it exists or is free. Does not commit."""
    amount = money(amount)
    if amount <= 0:
        return None
    exists = db.scalar(
        select(FeeDue.id).where(FeeDue.booking_id == booking.id, FeeDue.period == period)
    )
    if exists:
        return None
    due = FeeDue(
        booking_id=booking.id,
        student_id=booking.student_id,
        teacher_profile_id=booking.teacher_profile_id,
        period=period,
        fee_plan=booking.fee_plan or FeePlan.MONTHLY,
        description=description[:255],
        classes_count=classes_count,
        amount=amount,
        late_fee=Decimal("0.00"),
        due_date=today + timedelta(days=int(get_setting(db, "fees.days_to_pay"))),
        status=FeeDueStatus.DUE,
    )
    db.add(due)
    db.flush()
    notify(
        db,
        booking.student_id,
        "New fee due",
        f"{format_inr(amount)} for {description} is due by {due.due_date:%d %b %Y}.",
        link="/student/fees",
    )
    return due


def _billing_day(period: str, due_day: int) -> date:
    first, last = period_bounds(period)
    return first.replace(day=min(due_day, last.day))


def create_monthly_dues(db: Session, now: datetime) -> int:
    """The monthly fee cycle (Section 16.5), safe to run every hour.

    - Monthly plan: a due for this month once its billing day (fees.due_day) has come, for every
      accepted booking that has started; last month too, in case the job was down then. The
      first month is pro-rata when fees.prorate_first_month is on.
    - Per-class plan: on the billing day, a due for the classes attended last month.
    """
    today = local_date(now)
    due_day = int(get_setting(db, "fees.due_day"))
    prorate = bool(get_setting(db, "fees.prorate_first_month"))
    current = period_of(today)
    previous = previous_period(current)
    created = 0

    monthly_periods = [p for p in (previous, current) if _billing_day(p, due_day) <= today]
    monthly = db.scalars(
        select(Booking).where(
            Booking.status == BookingStatus.ACCEPTED, Booking.fee_plan == FeePlan.MONTHLY
        )
    ).all()
    for booking in monthly:
        accepted_on = local_date(booking.responded_at) if booking.responded_at else today
        for period in monthly_periods:
            first, last = period_bounds(period)
            if booking.start_date > last or accepted_on > last or booking.fee_amount is None:
                continue
            amount, note = booking.fee_amount, ""
            if prorate and first < booking.start_date:
                days = (last - booking.start_date).days + 1
                amount = booking.fee_amount * days / last.day
                note = f" (pro-rata from {booking.start_date:%d %b})"
            description = f"{booking.subject} tuition, {period_label(period)}{note}"
            if create_due(
                db, booking, period=period, amount=amount, description=description, today=today
            ):
                created += 1

    if _billing_day(current, due_day) <= today:
        created += _create_per_class_dues(db, previous, today)
    return created


def _create_per_class_dues(db: Session, period: str, today: date) -> int:
    first, last = period_bounds(period)
    window_start, window_end = day_start_utc(first), day_start_utc(last + timedelta(days=1))
    bookings = db.scalars(
        select(Booking).where(
            Booking.fee_plan == FeePlan.PER_CLASS,
            Booking.status.in_(
                (BookingStatus.ACCEPTED, BookingStatus.COMPLETED, BookingStatus.CANCELLED)
            ),
            Booking.responded_at.is_not(None),
            Booking.responded_at < window_end,
        )
    ).all()
    created = 0
    for booking in bookings:
        ended = booking.completed_at or booking.cancelled_at
        if (ended is not None and ended < window_start) or booking.fee_amount is None:
            continue
        start = max(window_start, booking.responded_at)
        end = min(window_end, ended) if ended else window_end
        count = attended_classes(db, booking, start, end)
        if not count:
            continue
        description = (
            f"{booking.subject} tuition, {count} class{'es' if count != 1 else ''}"
            f" in {period_label(period)}"
        )
        if create_due(
            db,
            booking,
            period=period,
            amount=booking.fee_amount * count,
            description=description,
            today=today,
            classes_count=count,
        ):
            created += 1
    return created


def attended_classes(db: Session, booking: Booking, start: datetime, end: datetime) -> int:
    """Classes of this booking's teacher the student attended (Present or Late) in [start, end)."""
    stmt = (
        select(func.count(AttendanceRecord.id))
        .join(LiveClass, LiveClass.id == AttendanceRecord.class_id)
        .where(
            LiveClass.teacher_profile_id == booking.teacher_profile_id,
            AttendanceRecord.student_id == booking.student_id,
            AttendanceRecord.status.in_((AttendanceStatus.PRESENT, AttendanceStatus.LATE)),
            LiveClass.starts_at >= start,
            LiveClass.starts_at < end,
        )
    )
    return db.scalar(stmt) or 0


def process_due_reminders(db: Session, now: datetime) -> None:
    """Reminders before and on the due date, Due -> Overdue, and the late fee after the grace
    period (Section 16.5). Each message is sent once (see the *_sent_at columns)."""
    today = local_date(now)
    days_before = int(get_setting(db, "fees.reminder_days_before"))
    grace = int(get_setting(db, "fees.grace_days"))
    late_fee = money(get_setting(db, "fees.late_fee"))

    for due in db.scalars(select(FeeDue).where(FeeDue.status.in_(OPEN_DUE_STATUSES))).all():
        owed = f"{format_inr(due.total)} for {due.description}"
        if due.status == FeeDueStatus.DUE:
            reminder_from = due.due_date - timedelta(days=days_before)
            if today > due.due_date:
                due.status = FeeDueStatus.OVERDUE
                if due.overdue_notice_sent_at is None:
                    due.overdue_notice_sent_at = now
                    notify(
                        db,
                        due.student_id,
                        "Fee overdue",
                        f"{owed} was due on {due.due_date:%d %b %Y}. Please pay it now.",
                        link="/student/fees",
                        sms=True,
                    )
            elif today == due.due_date:
                if due.reminder_due_sent_at is None:
                    due.reminder_due_sent_at = now
                    notify(
                        db,
                        due.student_id,
                        "Fee due today",
                        f"{owed} is due today.",
                        link="/student/fees",
                        sms=True,
                    )
            elif (
                days_before > 0
                and due.reminder_before_sent_at is None
                and today >= reminder_from
                # A due created inside the reminder window was just announced; skip the reminder.
                and local_date(due.created_at) < reminder_from
            ):
                due.reminder_before_sent_at = now
                notify(
                    db,
                    due.student_id,
                    "Fee due soon",
                    f"{owed} is due on {due.due_date:%d %b %Y}.",
                    link="/student/fees",
                )
        if (
            due.status == FeeDueStatus.OVERDUE
            and late_fee > 0
            and due.late_fee_applied_at is None
            and today > due.due_date + timedelta(days=grace)
        ):
            due.late_fee = late_fee
            due.late_fee_applied_at = now
            notify(
                db,
                due.student_id,
                "Late fee added",
                f"A late fee of {format_inr(late_fee)} was added to the {due.description} fee. "
                f"You now owe {format_inr(due.total)}.",
                link="/student/fees",
            )


# ---------------------------------------------------------------------------- lists


def list_dues_for_user(
    db: Session, user: User, params: PageParams, status: FeeDueStatus | None = None
) -> tuple[list[FeeDue], int]:
    """Students see their own dues; teachers see their students' dues. Open dues first."""
    stmt = select(FeeDue)
    if user.role == UserRole.STUDENT:
        stmt = stmt.where(FeeDue.student_id == user.id)
    else:
        profile = teachers_service.get_profile_for_user(db, user)
        stmt = stmt.where(FeeDue.teacher_profile_id == profile.id)
    if status:
        stmt = stmt.where(FeeDue.status == status)
    open_first = case(
        (FeeDue.status == FeeDueStatus.OVERDUE, 0), (FeeDue.status == FeeDueStatus.DUE, 1), else_=2
    )
    return paginate(db, stmt.order_by(open_first, FeeDue.due_date.desc(), FeeDue.id.desc()), params)


def list_payments_for_user(
    db: Session, user: User, params: PageParams
) -> tuple[list[Payment], int]:
    """Students see their payments and failed attempts; teachers see money received."""
    if user.role == UserRole.STUDENT:
        stmt = select(Payment).where(
            Payment.student_id == user.id, Payment.status != PaymentStatus.CREATED
        )
    else:
        profile = teachers_service.get_profile_for_user(db, user)
        stmt = select(Payment).where(
            Payment.teacher_profile_id == profile.id, Payment.status.in_(RECEIVED_STATUSES)
        )
    return paginate(db, stmt.order_by(Payment.id.desc()), params)


def get_payment_for_viewer(db: Session, user: User, payment_id: int) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise NotFound("Payment not found")
    if user.role == UserRole.ADMIN:
        return payment
    if user.role == UserRole.STUDENT and payment.student_id == user.id:
        return payment
    if user.role == UserRole.TEACHER:
        profile = teachers_service.get_profile_for_user(db, user)
        teacher_id = payment.fee_due.teacher_profile_id if payment.fee_due else None
        if profile.id in (teacher_id, payment.teacher_profile_id):
            return payment
    raise NotFound("Payment not found")


# ---------------------------------------------------------------------------- paying


def payment_config() -> PaymentConfig:
    gateway = settings.payment_gateway
    key_id = settings.razorpay_key_id if gateway == "razorpay" else None
    return PaymentConfig(gateway=gateway, key_id=key_id)


def start_payment(db: Session, student: User, due_id: int) -> CheckoutOrder:
    """Create a gateway order for a due (Pay Now). Each attempt is a new payment row."""
    due = db.get(FeeDue, due_id)
    if due is None or due.student_id != student.id:
        raise NotFound("Fee not found")
    if due.status == FeeDueStatus.PAID:
        raise Conflict("This fee is already paid", code="already_paid")
    gateway = active_gateway()
    payment = Payment(
        student_id=student.id,
        fee_due_id=due.id,
        teacher_profile_id=due.teacher_profile_id,
        amount=due.total,
        gateway=gateway.name,
        status=PaymentStatus.CREATED,
    )
    db.add(payment)
    db.flush()
    order = gateway.create_order(
        amount=payment.amount,
        receipt=f"payment-{payment.id}",
        notes={"payment_id": str(payment.id), "fee_due_id": str(due.id)},
    )
    payment.gateway_order_id = order.order_id
    db.commit()
    return CheckoutOrder(
        payment_id=payment.id,
        gateway=gateway.name,
        order_id=order.order_id,
        amount_paise=order.amount_paise,
        currency=order.currency,
        key_id=gateway.key_id,
        name=settings.platform_name,
        description=due.description[:255],
        prefill=CheckoutPrefill(name=student.name, email=student.email, contact=student.phone),
    )


def confirm_checkout(db: Session, student: User, data: CheckoutResult) -> Payment:
    """The browser reports a successful checkout. The signature is checked here, on the server,
    before anything is marked paid."""
    payment = db.scalar(
        select(Payment).where(Payment.gateway_order_id == data.razorpay_order_id).with_for_update()
    )
    if payment is None or payment.student_id != student.id:
        raise NotFound("Payment not found")
    if payment.status in RECEIVED_STATUSES:
        return payment  # already confirmed, e.g. by the webhook
    gateway = gateway_for(payment.gateway)
    verified = gateway.verify_checkout(
        order_id=data.razorpay_order_id,
        payment_id=data.razorpay_payment_id,
        signature=data.razorpay_signature,
    )
    if not verified:
        raise RuleViolation(
            "This payment could not be verified. If money left your account, it will be "
            "confirmed automatically or refunded.",
            code="payment_not_verified",
        )
    _mark_paid(db, payment, gateway_payment_id=data.razorpay_payment_id, method=None)
    db.commit()
    return payment


def report_failure(db: Session, student: User, payment_id: int, reason: str | None) -> Payment:
    """The checkout failed or was closed. Informational only: it never grants anything."""
    payment = db.get(Payment, payment_id)
    if payment is None or payment.student_id != student.id:
        raise NotFound("Payment not found")
    if payment.status == PaymentStatus.CREATED:
        payment.status = PaymentStatus.FAILED
        payment.failure_reason = (reason or "The payment did not go through")[:255]
        db.commit()
    return payment


def handle_webhook(db: Session, body: bytes, signature: str | None) -> str:
    """Razorpay webhooks: payment.captured, payment.failed, refund.processed, refund.failed.
    Idempotent: a repeated event changes nothing."""
    gateway = active_gateway()
    if not signature or not gateway.verify_webhook(body, signature):
        raise RuleViolation("Invalid webhook signature", code="invalid_signature")
    try:
        event = json.loads(body)
    except ValueError:
        raise RuleViolation("Invalid webhook body", code="invalid_body") from None
    kind = event.get("event", "")
    payload = event.get("payload", {})

    if kind in ("payment.captured", "payment.failed"):
        entity = payload.get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment = (
            db.scalar(select(Payment).where(Payment.gateway_order_id == order_id).with_for_update())
            if order_id
            else None
        )
        if payment is None:
            return "ignored"
        if kind == "payment.captured":
            if payment.status in RECEIVED_STATUSES:
                return "already paid"
            if entity.get("amount") != to_paise(payment.amount):
                logger.error("Webhook amount mismatch for payment %s: %s", payment.id, entity)
                return "amount mismatch"
            _mark_paid(
                db,
                payment,
                gateway_payment_id=entity.get("id"),
                method=_GATEWAY_METHODS.get(entity.get("method", "")),
                response=entity,
            )
        elif payment.status == PaymentStatus.CREATED:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = (entity.get("error_description") or "Payment failed")[:255]
    elif kind in ("refund.processed", "refund.failed"):
        entity = payload.get("refund", {}).get("entity", {})
        refund_id = entity.get("id")
        refund = (
            db.scalar(select(Refund).where(Refund.gateway_refund_id == refund_id).with_for_update())
            if refund_id
            else None
        )
        if refund is None or refund.status != RefundStatus.APPROVED:
            return "ignored"
        if kind == "refund.processed":
            _complete_refund(db, refund)
        else:
            refund.status = RefundStatus.FAILED
            refund.note = "The payment gateway could not process this refund"
    else:
        return "ignored"
    db.commit()
    return "ok"


def record_offline_payment(
    db: Session, teacher: User, due_id: int, data: OfflinePaymentCreate
) -> Payment:
    """Section 16.3: cash or bank transfer paid to the teacher directly. The admin sees it."""
    profile = teachers_service.get_profile_for_user(db, teacher)
    due = db.scalar(select(FeeDue).where(FeeDue.id == due_id).with_for_update())
    if due is None or due.teacher_profile_id != profile.id:
        raise NotFound("Fee not found")
    if due.status == FeeDueStatus.PAID:
        raise Conflict("This fee is already paid", code="already_paid")
    method = PaymentMethod(data.method)
    payment = Payment(
        student_id=due.student_id,
        fee_due_id=due.id,
        teacher_profile_id=profile.id,
        amount=due.total,
        gateway=OFFLINE_GATEWAY,
        method=method,
        status=PaymentStatus.CREATED,
        recorded_by_id=teacher.id,
        note=f"Reference: {data.reference}" if data.reference else None,
    )
    db.add(payment)
    db.flush()
    _mark_paid(db, payment, gateway_payment_id=None, method=method)
    db.commit()
    return payment


def _mark_paid(
    db: Session,
    payment: Payment,
    *,
    gateway_payment_id: str | None,
    method: PaymentMethod | None,
    response: dict | None = None,
) -> None:
    """Settle the due, fix commission and GST, write the ledger and notify. Does not commit."""
    now = utcnow()
    if gateway_payment_id:
        payment.gateway_payment_id = gateway_payment_id
    if method:
        payment.method = method
    if response is not None:
        payment.gateway_response = response
    payment.status = PaymentStatus.PAID
    payment.paid_at = now
    payment.failure_reason = None
    payment.receipt_number = f"RC-{now:%Y}-{payment.id:06d}"

    due = (
        db.scalar(select(FeeDue).where(FeeDue.id == payment.fee_due_id).with_for_update())
        if payment.fee_due_id
        else None
    )
    if due is not None and due.status == FeeDueStatus.PAID:
        _hold_duplicate(db, payment)
        return

    rate = money(get_setting(db, "commission.tuition_percent"))
    payment.commission_rate = rate
    payment.commission_amount = money(payment.amount * rate / 100)
    if get_setting(db, "gst.enabled"):
        gst_rate = money(get_setting(db, "gst.rate_percent"))
        payment.gst_rate = gst_rate
        payment.gst_amount = money(payment.amount - payment.amount / (1 + gst_rate / 100))
        payment.invoice_number = f"INV-{now:%Y}-{payment.id:06d}"
    if due is not None:
        due.status = FeeDueStatus.PAID
        due.paid_at = now

    add_ledger(
        db,
        LedgerEntryType.PAYMENT,
        payment.amount,
        teacher_profile_id=payment.teacher_profile_id,
        payment_id=payment.id,
        note=f"{payment.gateway} payment, receipt {payment.receipt_number}",
    )
    if payment.commission_amount:
        add_ledger(
            db,
            LedgerEntryType.COMMISSION,
            payment.commission_amount,
            teacher_profile_id=payment.teacher_profile_id,
            payment_id=payment.id,
            note=f"{rate}% commission",
        )

    paid = format_inr(payment.amount)
    what = due.description if due else "your fee"
    if payment.is_offline:
        notify(
            db,
            payment.student_id,
            "Payment recorded",
            f"Your teacher recorded {paid} received for {what}. Receipt {payment.receipt_number}.",
            link="/student/payments",
        )
        return
    notify(
        db,
        payment.student_id,
        "Payment successful",
        f"We received {paid} for {what}. Receipt {payment.receipt_number}.",
        link="/student/payments",
        sms=True,
    )
    if due is not None:
        notify(
            db,
            due.teacher_profile.user_id,
            "Fee received",
            f"{payment.student.name} paid {paid} for {what}.",
            link="/teacher/earnings",
        )


def _hold_duplicate(db: Session, payment: Payment) -> None:
    """Money arrived for a due that another payment already settled (two checkouts at once).
    Keep it out of the teacher's earnings and ask the admin to refund it."""
    payment.teacher_profile_id = None
    payment.commission_rate = Decimal("0")
    payment.commission_amount = Decimal("0.00")
    payment.note = "Duplicate payment for a fee that was already paid; held for a refund"
    add_ledger(
        db,
        LedgerEntryType.PAYMENT,
        payment.amount,
        payment_id=payment.id,
        note=f"duplicate payment {payment.receipt_number}, held for refund",
    )
    db.add(
        Refund(
            payment_id=payment.id,
            requested_by_id=payment.student_id,
            amount=payment.amount,
            reason="Duplicate payment: this fee was already paid",
            status=RefundStatus.REQUESTED,
        )
    )
    paid = format_inr(payment.amount)
    for admin_id in admin_user_ids(db):
        notify(
            db,
            admin_id,
            "Refund needed",
            f"{payment.student.name} paid {paid} twice for the same fee. Process the refund.",
            link="/admin/refunds",
        )
    notify(
        db,
        payment.student_id,
        "Payment received twice",
        f"This fee was already paid, so {paid} (receipt {payment.receipt_number}) "
        "will be refunded to you.",
        link="/student/payments",
    )


# ---------------------------------------------------------------------------- refunds


def refund_payment(db: Session, admin: User, payment_id: int, data: RefundCreate) -> Refund:
    """Section 16.6: Paid -> Refunded, in full or in part, by the admin."""
    payment = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if payment is None:
        raise NotFound("Payment not found")
    if payment.status not in (PaymentStatus.PAID, PaymentStatus.PARTIALLY_REFUNDED):
        raise RuleViolation("Only a paid payment can be refunded", code="not_refundable")
    in_flight = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(
            Refund.payment_id == payment.id,
            Refund.status.in_((RefundStatus.REQUESTED, RefundStatus.APPROVED)),
        )
    )
    available = money(payment.amount - payment.refunded_amount - money(in_flight))
    amount = money(data.amount) if data.amount is not None else available
    if amount <= 0 or amount > available:
        raise RuleViolation(
            f"You can refund at most {format_inr(available)} of this payment",
            code="refund_too_large",
        )
    refund = Refund(
        payment_id=payment.id,
        requested_by_id=admin.id,
        amount=amount,
        reason=data.reason,
        status=RefundStatus.REQUESTED,
    )
    db.add(refund)
    db.flush()
    _send_refund(db, refund)
    db.commit()
    return refund


def process_refund_request(db: Session, refund_id: int) -> Refund:
    """Send a requested refund (e.g. a duplicate payment) to the gateway."""
    refund = db.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
    if refund is None:
        raise NotFound("Refund not found")
    if refund.status != RefundStatus.REQUESTED:
        raise RuleViolation("Only a requested refund can be processed", code="invalid_status")
    _send_refund(db, refund)
    db.commit()
    return refund


def reject_refund(db: Session, refund_id: int, reason: str) -> Refund:
    refund = db.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
    if refund is None:
        raise NotFound("Refund not found")
    if refund.status != RefundStatus.REQUESTED:
        raise RuleViolation("Only a requested refund can be rejected", code="invalid_status")
    refund.status = RefundStatus.REJECTED
    refund.note = reason
    notify(
        db,
        refund.payment.student_id,
        "Refund not approved",
        f"The refund of {format_inr(refund.amount)} was not approved: {reason}",
        link="/student/payments",
    )
    db.commit()
    return refund


def _send_refund(db: Session, refund: Refund) -> None:
    payment = refund.payment
    if payment.is_offline:
        # The money is with the teacher; the platform only records that it went back.
        refund.note = "Returned by the teacher directly, outside the platform"
        _complete_refund(db, refund)
        return
    result = gateway_for(payment.gateway).refund(
        payment_id=payment.gateway_payment_id or "",
        amount=refund.amount,
        notes={"refund_id": str(refund.id)},
    )
    refund.gateway_refund_id = result.refund_id
    if result.processed:
        _complete_refund(db, refund)
    else:
        refund.status = RefundStatus.APPROVED  # the gateway confirms it by webhook


def _complete_refund(db: Session, refund: Refund) -> None:
    payment = refund.payment
    refund.status = RefundStatus.PROCESSED
    refund.processed_at = utcnow()
    if payment.amount:
        refund.commission_reversed = money(
            payment.commission_amount * refund.amount / payment.amount
        )
    payment.refunded_amount = money(payment.refunded_amount + refund.amount)
    payment.status = (
        PaymentStatus.REFUNDED
        if payment.refunded_amount >= payment.amount
        else PaymentStatus.PARTIALLY_REFUNDED
    )
    add_ledger(
        db,
        LedgerEntryType.REFUND,
        -refund.amount,
        teacher_profile_id=payment.teacher_profile_id,
        payment_id=payment.id,
        refund_id=refund.id,
        note=refund.reason,
    )
    if refund.commission_reversed:
        add_ledger(
            db,
            LedgerEntryType.COMMISSION,
            -refund.commission_reversed,
            teacher_profile_id=payment.teacher_profile_id,
            payment_id=payment.id,
            refund_id=refund.id,
            note="commission returned with the refund",
        )
    how = (
        "Your teacher returns it to you directly."
        if payment.is_offline
        else "It can take a few working days to reach your account."
    )
    notify(
        db,
        payment.student_id,
        "Refund processed",
        f"{format_inr(refund.amount)} for receipt {payment.receipt_number} was refunded. {how}",
        link="/student/payments",
    )
