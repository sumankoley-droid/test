import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.fields import Name, UTCDateTime
from app.modules.bookings.models import FeePlan
from app.modules.payments.models import (
    FeeDueStatus,
    PaymentMethod,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    VerificationStatus,
)


class FeeDueRead(BaseModel):
    id: int
    booking_id: int
    student_id: int
    student_name: str
    teacher_id: int
    teacher_name: str
    subject: str
    period: str  # YYYY-MM
    period_label: str  # "December 2026"
    description: str
    fee_plan: FeePlan
    classes_count: int | None
    amount: Decimal
    late_fee: Decimal
    total: Decimal
    due_date: date
    status: FeeDueStatus
    paid_at: UTCDateTime | None
    payment_id: int | None  # the payment that settled it


class PaymentRead(BaseModel):
    id: int
    fee_due_id: int | None
    student_id: int
    student_name: str
    teacher_id: int | None
    teacher_name: str | None
    description: str | None
    period_label: str | None
    amount: Decimal
    refunded_amount: Decimal
    commission_amount: Decimal
    gateway: str
    method: PaymentMethod | None
    status: PaymentStatus
    receipt_number: str | None
    invoice_number: str | None
    gateway_payment_id: str | None
    failure_reason: str | None
    note: str | None
    paid_at: UTCDateTime | None
    created_at: UTCDateTime


class PaymentConfig(BaseModel):
    gateway: Literal["none", "fake", "razorpay"]
    key_id: str | None  # Razorpay's public key, for checkout.js
    currency: str = "INR"


class CheckoutPrefill(BaseModel):
    name: str
    email: str
    contact: str


class CheckoutOrder(BaseModel):
    """What the browser needs to open the gateway's checkout for one payment."""

    payment_id: int
    gateway: Literal["razorpay", "fake"]
    order_id: str
    amount_paise: int
    currency: str
    key_id: str | None
    name: str
    description: str
    prefill: CheckoutPrefill


class CheckoutResult(BaseModel):
    """What Razorpay's checkout hands back to the browser on success. Verified on the server."""

    razorpay_order_id: str = Field(min_length=1, max_length=100)
    razorpay_payment_id: str = Field(min_length=1, max_length=100)
    razorpay_signature: str = Field(min_length=1, max_length=200)


class PaymentFailure(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class OfflinePaymentCreate(BaseModel):
    method: Literal["cash", "bank_transfer"]
    reference: str | None = Field(default=None, max_length=100)


class RefundCreate(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0, decimal_places=2)  # None = all that is left
    reason: str = Field(min_length=3, max_length=500)


class ReasonBody(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class RefundRead(BaseModel):
    id: int
    payment_id: int
    receipt_number: str | None
    student_name: str
    teacher_name: str | None
    gateway: str
    amount: Decimal
    reason: str
    status: RefundStatus
    gateway_refund_id: str | None
    note: str | None
    processed_at: UTCDateTime | None
    created_at: UTCDateTime


class Earnings(BaseModel):
    """A teacher's money in one place (Section 16.7). Amounts are after refunds."""

    commission_rate: Decimal  # the current rate; each payment keeps the rate it was paid at
    gross_collected: Decimal  # online + offline
    online_collected: Decimal
    offline_collected: Decimal  # cash and bank transfers the teacher received directly
    commission: Decimal
    net_earnings: Decimal  # gross - commission
    paid_out: Decimal
    payout_in_progress: Decimal
    pending_payout: Decimal  # online share not yet in a payout; negative = commission owed


_ACCOUNT = re.compile(r"^\d{9,18}$")
_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
_UPI = re.compile(r"^[\w.\-]{2,256}@[A-Za-z]{2,64}$")


class BankDetailsWrite(BaseModel):
    account_holder: Name
    account_number: str | None = None
    ifsc: str | None = None
    upi_id: str | None = None

    @field_validator("account_number", "ifsc", "upi_id", mode="before")
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.replace(" ", "").strip()
            return value or None
        return value

    @field_validator("account_number")
    @classmethod
    def _check_account(cls, value: str | None) -> str | None:
        if value is not None and not _ACCOUNT.match(value):
            raise ValueError("an account number has 9 to 18 digits")
        return value

    @field_validator("ifsc")
    @classmethod
    def _check_ifsc(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.upper()
            if not _IFSC.match(value):
                raise ValueError("an IFSC looks like SBIN0001234")
        return value

    @field_validator("upi_id")
    @classmethod
    def _check_upi(cls, value: str | None) -> str | None:
        if value is not None and not _UPI.match(value):
            raise ValueError("a UPI ID looks like name@bank")
        return value

    @model_validator(mode="after")
    def _account_or_upi(self) -> "BankDetailsWrite":
        if bool(self.account_number) != bool(self.ifsc):
            raise ValueError("Give both the account number and the IFSC")
        if not self.account_number and not self.upi_id:
            raise ValueError("Give a bank account (number and IFSC) or a UPI ID")
        return self


class BankDetailsRead(BaseModel):
    account_holder: str
    account_number_masked: str | None
    ifsc: str | None
    upi_id_masked: str | None
    verification_status: VerificationStatus
    rejection_reason: str | None
    updated_at: UTCDateTime


class BankDetailsAdminRead(BaseModel):
    """Full details: the admin needs them to verify the account and send payouts."""

    id: int
    teacher_id: int
    teacher_name: str
    account_holder: str
    account_number: str | None
    ifsc: str | None
    upi_id: str | None
    verification_status: VerificationStatus
    rejection_reason: str | None
    updated_at: UTCDateTime


class PayoutRead(BaseModel):
    id: int
    teacher_id: int
    teacher_name: str
    period_start: date
    period_end: date
    gross_amount: Decimal
    commission_amount: Decimal
    offline_amount: Decimal
    net_amount: Decimal
    status: PayoutStatus
    payout_reference: str | None
    note: str | None
    paid_at: UTCDateTime | None
    created_at: UTCDateTime


class PendingPayout(BaseModel):
    """What a payout created now would contain for one teacher."""

    teacher_id: int
    teacher_name: str
    gross_amount: Decimal
    commission_amount: Decimal
    offline_amount: Decimal
    net_amount: Decimal
    items: int
    bank_verified: bool


class PayoutCreate(BaseModel):
    teacher_id: int
    note: str | None = Field(default=None, max_length=255)


class PayoutPaid(BaseModel):
    reference: str = Field(min_length=3, max_length=100)  # e.g. the bank transfer UTR


class FinanceSummary(BaseModel):
    """Section 16.8. With a month, revenue figures cover payments made in that month."""

    month: str | None
    total_revenue: Decimal  # fees received (online + offline) minus refunds
    online_revenue: Decimal
    offline_revenue: Decimal
    refunded: Decimal
    commission_earned: Decimal
    pending_dues: Decimal
    overdue_amount: Decimal
    overdue_count: int
    paid_out: Decimal
    payments_count: int
    bank_details_to_verify: int
    refunds_to_review: int
