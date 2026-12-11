"""Fees, payments, refunds and teacher payouts (Section 16), shared by course sales (Section 18).

Card and UPI details are never stored: the payment gateway handles them.

How money moves
- A FeeDue is what a student owes for one booking and one period (YYYY-MM).
- A Payment settles one due. It becomes Paid only when the gateway confirms it to the server,
  or when the teacher records cash or a bank transfer received directly ("offline").
- Commission is fixed on the payment when it is paid (commission.tuition_percent at that time).
- A payout sends the teacher's share of online payments to their bank account. Payments and
  refunds are attached to the payout that settles them. Offline money is already with the
  teacher, so its commission is deducted from the payout.
- Every payment, commission, refund and payout is written to ledger_entries (append-only).
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.db.base import Base, IdMixin, Money, TimestampMixin, fk, str_enum
from app.modules.bookings.models import FeePlan

if TYPE_CHECKING:
    from app.modules.bookings.models import Booking
    from app.modules.teachers.models import TeacherProfile
    from app.modules.users.models import User


class FeeDueStatus(StrEnum):
    DUE = "due"
    OVERDUE = "overdue"
    PAID = "paid"


OPEN_DUE_STATUSES = (FeeDueStatus.DUE, FeeDueStatus.OVERDUE)


class PaymentStatus(StrEnum):
    CREATED = "created"  # gateway order created, not yet paid
    PAID = "paid"  # confirmed by the gateway on the server, or recorded offline by the teacher
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


# Money was received for these (some of it may have been refunded since).
RECEIVED_STATUSES = (PaymentStatus.PAID, PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED)


class PaymentMethod(StrEnum):
    UPI = "upi"
    CARD = "card"
    NETBANKING = "netbanking"
    WALLET = "wallet"
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"


OFFLINE_GATEWAY = "offline"


class RefundStatus(StrEnum):
    REQUESTED = "requested"  # waiting for the admin (e.g. a duplicate payment)
    APPROVED = "approved"  # sent to the gateway, waiting for its confirmation
    REJECTED = "rejected"
    PROCESSED = "processed"
    FAILED = "failed"


class PayoutStatus(StrEnum):
    PENDING = "pending"  # created, waiting for the admin's bank transfer
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"  # cancelled; its payments and refunds go back to the next payout


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class LedgerEntryType(StrEnum):
    PAYMENT = "payment"
    REFUND = "refund"
    COMMISSION = "commission"
    PAYOUT = "payout"


class FeeDue(IdMixin, TimestampMixin, Base):
    """Spec table 21. One per booking per period; the unique pair stops double billing."""

    __tablename__ = "fee_dues"
    __table_args__ = (UniqueConstraint("booking_id", "period", name="uq_fee_dues_booking_period"),)

    booking_id: Mapped[int] = fk("bookings.id")
    student_id: Mapped[int] = fk("users.id")
    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    period: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    fee_plan: Mapped[FeePlan] = mapped_column(str_enum(FeePlan), default=FeePlan.MONTHLY)
    description: Mapped[str] = mapped_column(String(255), default="")
    classes_count: Mapped[int | None] = mapped_column(SmallInteger)  # per-class dues only
    amount: Mapped[Decimal] = mapped_column(Money)
    late_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    due_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[FeeDueStatus] = mapped_column(
        str_enum(FeeDueStatus), default=FeeDueStatus.DUE, index=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Reminder bookkeeping, so the reminder job never sends the same message twice.
    reminder_before_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    reminder_due_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    overdue_notice_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    late_fee_applied_at: Mapped[datetime | None] = mapped_column(DateTime)

    booking: Mapped["Booking"] = relationship(lazy="selectin")
    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")
    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")

    @property
    def total(self) -> Decimal:
        return self.amount + self.late_fee


class Payment(IdMixin, TimestampMixin, Base):
    """Spec table 22. Pays exactly one fee due or one course order."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("(fee_due_id IS NULL) <> (course_order_id IS NULL)", name="one_target"),
    )

    student_id: Mapped[int] = fk("users.id")
    fee_due_id: Mapped[int | None] = fk("fee_dues.id", nullable=True)
    course_order_id: Mapped[int | None] = fk("course_orders.id", nullable=True)
    # Whose earnings this is. None for a duplicate payment that is held for a refund.
    teacher_profile_id: Mapped[int | None] = fk("teacher_profiles.id", nullable=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    gateway: Mapped[str] = mapped_column(String(30))  # razorpay, fake (development) or offline
    gateway_order_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    method: Mapped[PaymentMethod | None] = mapped_column(str_enum(PaymentMethod))
    status: Mapped[PaymentStatus] = mapped_column(
        str_enum(PaymentStatus), default=PaymentStatus.CREATED, index=True
    )
    receipt_number: Mapped[str | None] = mapped_column(String(30), unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255))
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    commission_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    refunded_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    # GST invoice details, fixed when paid (only when gst.enabled was on at that time).
    gst_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    gst_amount: Mapped[Decimal | None] = mapped_column(Money)
    invoice_number: Mapped[str | None] = mapped_column(String(30), unique=True)
    payout_id: Mapped[int | None] = fk("teacher_payouts.id", nullable=True)
    recorded_by_id: Mapped[int | None] = fk("users.id", nullable=True)  # teacher, for offline
    note: Mapped[str | None] = mapped_column(String(255))
    gateway_response: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    fee_due: Mapped["FeeDue | None"] = relationship(lazy="selectin")
    student: Mapped["User"] = relationship(foreign_keys=[student_id], lazy="selectin")

    @property
    def is_offline(self) -> bool:
        return self.gateway == OFFLINE_GATEWAY


class Refund(IdMixin, TimestampMixin, Base):
    """Spec table 23."""

    __tablename__ = "refunds"

    payment_id: Mapped[int] = fk("payments.id")
    requested_by_id: Mapped[int] = fk("users.id")
    amount: Mapped[Decimal] = mapped_column(Money)
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[RefundStatus] = mapped_column(
        str_enum(RefundStatus), default=RefundStatus.REQUESTED, index=True
    )
    gateway_refund_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    # The platform gives back this share of its commission when the refund is processed.
    commission_reversed: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    payout_id: Mapped[int | None] = fk("teacher_payouts.id", nullable=True)
    note: Mapped[str | None] = mapped_column(String(255))

    payment: Mapped["Payment"] = relationship(lazy="selectin")


class TeacherPayout(IdMixin, TimestampMixin, Base):
    """Spec table 24. net = gross - commission - offline (offline money is already with the
    teacher)."""

    __tablename__ = "teacher_payouts"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id")
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    gross_amount: Mapped[Decimal] = mapped_column(Money)
    commission_amount: Mapped[Decimal] = mapped_column(Money)
    offline_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    net_amount: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[PayoutStatus] = mapped_column(
        str_enum(PayoutStatus), default=PayoutStatus.PENDING, index=True
    )
    payout_reference: Mapped[str | None] = mapped_column(String(100))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by_id: Mapped[int | None] = fk("users.id", nullable=True)
    note: Mapped[str | None] = mapped_column(String(255))

    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")


class TeacherBankDetail(IdMixin, TimestampMixin, Base):
    """Spec table 25. Account number and UPI ID are encrypted before they are stored."""

    __tablename__ = "teacher_bank_details"

    teacher_profile_id: Mapped[int] = fk("teacher_profiles.id", unique=True)
    account_holder: Mapped[str] = mapped_column(String(120))
    account_number_encrypted: Mapped[str | None] = mapped_column(String(512))
    ifsc: Mapped[str | None] = mapped_column(String(11))
    upi_id_encrypted: Mapped[str | None] = mapped_column(String(512))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        str_enum(VerificationStatus), default=VerificationStatus.PENDING
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(255))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)

    teacher_profile: Mapped["TeacherProfile"] = relationship(lazy="selectin")


class LedgerEntry(IdMixin, Base):
    """The permanent transaction log (Sections 16.9 and 18.14). Append-only."""

    __tablename__ = "ledger_entries"

    entry_type: Mapped[LedgerEntryType] = mapped_column(str_enum(LedgerEntryType), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)  # signed: money out is negative
    teacher_profile_id: Mapped[int | None] = fk("teacher_profiles.id", nullable=True)
    payment_id: Mapped[int | None] = fk("payments.id", nullable=True)
    refund_id: Mapped[int | None] = fk("refunds.id", nullable=True)
    payout_id: Mapped[int | None] = fk("teacher_payouts.id", nullable=True)
    note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True, default=utcnow)
