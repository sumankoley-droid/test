"""Teacher earnings, bank details and payouts (Section 16.7).

A teacher's share of a payment is its amount minus the commission fixed when it was paid.
Online money is collected by the platform and paid out; offline money (cash, bank transfer) is
already with the teacher, so the commission on it is deducted from the next payout.
"""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.clock import local_today, utcnow
from app.core.crypto import decrypt_text, encrypt_text, mask
from app.core.exceptions import NotFound, RuleViolation
from app.core.pagination import PageParams, paginate
from app.modules.admin.platform_settings import get_setting
from app.modules.notifications.service import notify
from app.modules.payments.common import add_ledger, admin_user_ids, format_inr, local_date, money
from app.modules.payments.models import (
    OFFLINE_GATEWAY,
    RECEIVED_STATUSES,
    LedgerEntryType,
    Payment,
    PayoutStatus,
    Refund,
    RefundStatus,
    TeacherBankDetail,
    TeacherPayout,
    VerificationStatus,
)
from app.modules.payments.schemas import (
    BankDetailsAdminRead,
    BankDetailsRead,
    BankDetailsWrite,
    Earnings,
    PayoutCreate,
    PayoutRead,
    PendingPayout,
)
from app.modules.teachers import service as teachers_service
from app.modules.teachers.models import TeacherProfile
from app.modules.users.models import User, UserRole

OPEN_PAYOUT_STATUSES = (PayoutStatus.PENDING, PayoutStatus.PROCESSING)

# ---------------------------------------------------------------------------- earnings


def earnings(db: Session, teacher: User) -> Earnings:
    profile = teachers_service.get_profile_for_user(db, teacher)
    pid = profile.id

    def total(stmt) -> Decimal:  # noqa: ANN001
        return money(db.scalar(stmt))

    received = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.teacher_profile_id == pid, Payment.status.in_(RECEIVED_STATUSES)
    )
    refunded = (
        select(func.coalesce(func.sum(Refund.amount), 0))
        .join(Payment, Payment.id == Refund.payment_id)
        .where(Payment.teacher_profile_id == pid, Refund.status == RefundStatus.PROCESSED)
    )
    online = total(received.where(Payment.gateway != OFFLINE_GATEWAY)) - total(
        refunded.where(Payment.gateway != OFFLINE_GATEWAY)
    )
    offline = total(received.where(Payment.gateway == OFFLINE_GATEWAY)) - total(
        refunded.where(Payment.gateway == OFFLINE_GATEWAY)
    )
    commission = total(
        select(func.coalesce(func.sum(Payment.commission_amount), 0)).where(
            Payment.teacher_profile_id == pid, Payment.status.in_(RECEIVED_STATUSES)
        )
    ) - total(
        select(func.coalesce(func.sum(Refund.commission_reversed), 0))
        .join(Payment, Payment.id == Refund.payment_id)
        .where(Payment.teacher_profile_id == pid, Refund.status == RefundStatus.PROCESSED)
    )
    payouts = select(func.coalesce(func.sum(TeacherPayout.net_amount), 0)).where(
        TeacherPayout.teacher_profile_id == pid
    )
    paid_out = total(payouts.where(TeacherPayout.status == PayoutStatus.PAID))
    in_progress = total(payouts.where(TeacherPayout.status.in_(OPEN_PAYOUT_STATUSES)))
    gross = online + offline
    return Earnings(
        commission_rate=money(get_setting(db, "commission.tuition_percent")),
        gross_collected=gross,
        online_collected=online,
        offline_collected=offline,
        commission=commission,
        net_earnings=gross - commission,
        paid_out=paid_out,
        payout_in_progress=in_progress,
        pending_payout=online - commission - paid_out - in_progress,
    )


# ---------------------------------------------------------------------------- bank details


def _mask_upi(upi: str) -> str:
    name, _, bank = upi.partition("@")
    return f"{name[:2]}{'*' * max(len(name) - 2, 2)}@{bank}"


def bank_to_read(detail: TeacherBankDetail) -> BankDetailsRead:
    account = (
        decrypt_text(detail.account_number_encrypted) if detail.account_number_encrypted else None
    )
    upi = decrypt_text(detail.upi_id_encrypted) if detail.upi_id_encrypted else None
    return BankDetailsRead(
        account_holder=detail.account_holder,
        account_number_masked=mask(account) if account else None,
        ifsc=detail.ifsc,
        upi_id_masked=_mask_upi(upi) if upi else None,
        verification_status=detail.verification_status,
        rejection_reason=detail.rejection_reason,
        updated_at=detail.updated_at,
    )


def bank_to_admin_read(detail: TeacherBankDetail) -> BankDetailsAdminRead:
    return BankDetailsAdminRead(
        id=detail.id,
        teacher_id=detail.teacher_profile_id,
        teacher_name=detail.teacher_profile.name,
        account_holder=detail.account_holder,
        account_number=(
            decrypt_text(detail.account_number_encrypted)
            if detail.account_number_encrypted
            else None
        ),
        ifsc=detail.ifsc,
        upi_id=decrypt_text(detail.upi_id_encrypted) if detail.upi_id_encrypted else None,
        verification_status=detail.verification_status,
        rejection_reason=detail.rejection_reason,
        updated_at=detail.updated_at,
    )


def _bank_for(db: Session, teacher_profile_id: int) -> TeacherBankDetail | None:
    return db.scalar(
        select(TeacherBankDetail).where(TeacherBankDetail.teacher_profile_id == teacher_profile_id)
    )


def get_bank_details(db: Session, teacher: User) -> BankDetailsRead | None:
    profile = teachers_service.get_profile_for_user(db, teacher)
    detail = _bank_for(db, profile.id)
    return bank_to_read(detail) if detail else None


def save_bank_details(db: Session, teacher: User, data: BankDetailsWrite) -> BankDetailsRead:
    """Any change goes back to the admin for verification before the next payout."""
    profile = teachers_service.get_profile_for_user(db, teacher)
    detail = _bank_for(db, profile.id)
    if detail is None:
        detail = TeacherBankDetail(teacher_profile_id=profile.id)
        db.add(detail)
    detail.account_holder = data.account_holder
    detail.account_number_encrypted = (
        encrypt_text(data.account_number) if data.account_number else None
    )
    detail.ifsc = data.ifsc
    detail.upi_id_encrypted = encrypt_text(data.upi_id) if data.upi_id else None
    detail.verification_status = VerificationStatus.PENDING
    detail.rejection_reason = None
    detail.verified_at = None
    for admin_id in admin_user_ids(db):
        notify(
            db,
            admin_id,
            "Bank details to verify",
            f"{teacher.name} updated their bank details.",
            link="/admin/payouts",
            email=False,
        )
    db.commit()
    db.refresh(detail)
    return bank_to_read(detail)


def list_bank_details(db: Session, status: VerificationStatus | None) -> list[TeacherBankDetail]:
    stmt = select(TeacherBankDetail)
    if status:
        stmt = stmt.where(TeacherBankDetail.verification_status == status)
    return list(db.scalars(stmt.order_by(TeacherBankDetail.updated_at.desc())))


def review_bank_details(
    db: Session, detail_id: int, *, approve: bool, reason: str | None = None
) -> TeacherBankDetail:
    detail = db.get(TeacherBankDetail, detail_id)
    if detail is None:
        raise NotFound("Bank details not found")
    if approve:
        detail.verification_status = VerificationStatus.VERIFIED
        detail.verified_at = utcnow()
        detail.rejection_reason = None
        title, message = "Bank details verified", "Your bank details are verified for payouts."
    else:
        detail.verification_status = VerificationStatus.REJECTED
        detail.rejection_reason = reason
        title = "Bank details need changes"
        message = f"Your bank details were not verified: {reason} Please correct them."
    notify(db, detail.teacher_profile.user_id, title, message, link="/teacher/bank-details")
    db.commit()
    return detail


# ---------------------------------------------------------------------------- payouts


@dataclass
class _Totals:
    gross: Decimal
    commission: Decimal
    offline: Decimal
    net: Decimal
    items: int


def _unsettled(
    db: Session, teacher_profile_id: int, *, lock: bool = False
) -> tuple[list[Payment], list[Refund]]:
    """Received payments and processed refunds not yet in a payout."""
    payments = select(Payment).where(
        Payment.teacher_profile_id == teacher_profile_id,
        Payment.status.in_(RECEIVED_STATUSES),
        Payment.payout_id.is_(None),
    )
    refunds = (
        select(Refund)
        .join(Payment, Payment.id == Refund.payment_id)
        .where(
            Payment.teacher_profile_id == teacher_profile_id,
            Refund.status == RefundStatus.PROCESSED,
            Refund.payout_id.is_(None),
        )
    )
    if lock:
        payments, refunds = payments.with_for_update(), refunds.with_for_update()
    return list(db.scalars(payments)), list(db.scalars(refunds))


def _totals(payments: list[Payment], refunds: list[Refund]) -> _Totals:
    online = sum((p.amount for p in payments if not p.is_offline), Decimal("0")) - sum(
        (r.amount for r in refunds if not r.payment.is_offline), Decimal("0")
    )
    offline = sum((p.amount for p in payments if p.is_offline), Decimal("0")) - sum(
        (r.amount for r in refunds if r.payment.is_offline), Decimal("0")
    )
    commission = sum((p.commission_amount for p in payments), Decimal("0")) - sum(
        (r.commission_reversed for r in refunds), Decimal("0")
    )
    gross = online + offline
    return _Totals(
        gross=money(gross),
        commission=money(commission),
        offline=money(offline),
        net=money(gross - commission - offline),
        items=len(payments) + len(refunds),
    )


def pending_payouts(db: Session) -> list[PendingPayout]:
    """What a payout created now would contain, for every teacher with unsettled money."""
    teacher_ids = set(
        db.scalars(
            select(Payment.teacher_profile_id).where(
                Payment.teacher_profile_id.is_not(None),
                Payment.status.in_(RECEIVED_STATUSES),
                Payment.payout_id.is_(None),
            )
        )
    ) | set(
        db.scalars(
            select(Payment.teacher_profile_id)
            .join(Refund, Refund.payment_id == Payment.id)
            .where(
                Payment.teacher_profile_id.is_not(None),
                Refund.status == RefundStatus.PROCESSED,
                Refund.payout_id.is_(None),
            )
        )
    )
    rows = []
    for teacher_id in teacher_ids:
        profile = db.get(TeacherProfile, teacher_id)
        if profile is None:
            continue
        totals = _totals(*_unsettled(db, teacher_id))
        bank = _bank_for(db, teacher_id)
        rows.append(
            PendingPayout(
                teacher_id=teacher_id,
                teacher_name=profile.name,
                gross_amount=totals.gross,
                commission_amount=totals.commission,
                offline_amount=totals.offline,
                net_amount=totals.net,
                items=totals.items,
                bank_verified=bank is not None
                and bank.verification_status == VerificationStatus.VERIFIED,
            )
        )
    return sorted(rows, key=lambda r: r.net_amount, reverse=True)


def create_payout(db: Session, admin: User, data: PayoutCreate) -> TeacherPayout:
    """Settle everything not yet paid out for one teacher. The admin then sends the money and
    marks the payout paid with the bank reference."""
    profile = db.get(TeacherProfile, data.teacher_id)
    if profile is None:
        raise NotFound("Teacher not found")
    bank = _bank_for(db, profile.id)
    if bank is None or bank.verification_status != VerificationStatus.VERIFIED:
        raise RuleViolation(
            "Verify the teacher's bank details before paying them", code="bank_not_verified"
        )
    payments, refunds = _unsettled(db, profile.id, lock=True)
    totals = _totals(payments, refunds)
    if totals.net <= 0:
        message = "There is nothing to pay out"
        if totals.net < 0:
            message += (
                f": {format_inr(-totals.net)} of commission on cash payments is still owed and "
                "comes off the next online payments"
            )
        raise RuleViolation(message, code="nothing_to_pay")
    days = [local_date(p.paid_at) for p in payments if p.paid_at] + [
        local_date(r.processed_at) for r in refunds if r.processed_at
    ]
    today = local_today()
    payout = TeacherPayout(
        teacher_profile_id=profile.id,
        period_start=min(days, default=today),
        period_end=today,
        gross_amount=totals.gross,
        commission_amount=totals.commission,
        offline_amount=totals.offline,
        net_amount=totals.net,
        status=PayoutStatus.PENDING,
        created_by_id=admin.id,
        note=data.note,
    )
    db.add(payout)
    db.flush()
    for item in (*payments, *refunds):
        item.payout_id = payout.id
    db.commit()
    return payout


def mark_payout_paid(db: Session, payout_id: int, reference: str) -> TeacherPayout:
    payout = db.scalar(select(TeacherPayout).where(TeacherPayout.id == payout_id).with_for_update())
    if payout is None:
        raise NotFound("Payout not found")
    if payout.status not in OPEN_PAYOUT_STATUSES:
        raise RuleViolation(f"This payout is already {payout.status.value}", code="invalid_status")
    payout.status = PayoutStatus.PAID
    payout.paid_at = utcnow()
    payout.payout_reference = reference
    add_ledger(
        db,
        LedgerEntryType.PAYOUT,
        -payout.net_amount,
        teacher_profile_id=payout.teacher_profile_id,
        payout_id=payout.id,
        note=f"payout, reference {reference}",
    )
    notify(
        db,
        payout.teacher_profile.user_id,
        "Payout sent",
        f"{format_inr(payout.net_amount)} was sent to your bank account (reference {reference}).",
        link="/teacher/earnings?tab=payouts",
        sms=True,
    )
    db.commit()
    return payout


def cancel_payout(db: Session, payout_id: int, reason: str) -> TeacherPayout:
    """Its payments and refunds go back into the next payout."""
    payout = db.scalar(select(TeacherPayout).where(TeacherPayout.id == payout_id).with_for_update())
    if payout is None:
        raise NotFound("Payout not found")
    if payout.status not in OPEN_PAYOUT_STATUSES:
        raise RuleViolation(f"This payout is already {payout.status.value}", code="invalid_status")
    payout.status = PayoutStatus.FAILED
    payout.note = reason
    db.execute(update(Payment).where(Payment.payout_id == payout.id).values(payout_id=None))
    db.execute(update(Refund).where(Refund.payout_id == payout.id).values(payout_id=None))
    db.commit()
    return payout


def payout_to_read(payout: TeacherPayout) -> PayoutRead:
    return PayoutRead(
        id=payout.id,
        teacher_id=payout.teacher_profile_id,
        teacher_name=payout.teacher_profile.name,
        period_start=payout.period_start,
        period_end=payout.period_end,
        gross_amount=payout.gross_amount,
        commission_amount=payout.commission_amount,
        offline_amount=payout.offline_amount,
        net_amount=payout.net_amount,
        status=payout.status,
        payout_reference=payout.payout_reference,
        note=payout.note,
        paid_at=payout.paid_at,
        created_at=payout.created_at,
    )


def list_payouts(
    db: Session,
    params: PageParams,
    *,
    teacher_profile_id: int | None = None,
    status: PayoutStatus | None = None,
) -> tuple[list[TeacherPayout], int]:
    stmt = select(TeacherPayout)
    if teacher_profile_id is not None:
        stmt = stmt.where(TeacherPayout.teacher_profile_id == teacher_profile_id)
    if status:
        stmt = stmt.where(TeacherPayout.status == status)
    return paginate(db, stmt.order_by(TeacherPayout.id.desc()), params)


def list_my_payouts(
    db: Session, teacher: User, params: PageParams
) -> tuple[list[TeacherPayout], int]:
    profile = teachers_service.get_profile_for_user(db, teacher)
    return list_payouts(db, params, teacher_profile_id=profile.id)


def get_payout_for_viewer(db: Session, user: User, payout_id: int) -> TeacherPayout:
    payout = db.get(TeacherPayout, payout_id)
    if payout is None:
        raise NotFound("Payout not found")
    if user.role == UserRole.ADMIN:
        return payout
    if user.role == UserRole.TEACHER:
        profile = teachers_service.get_profile_for_user(db, user)
        if payout.teacher_profile_id == profile.id:
            return payout
    raise NotFound("Payout not found")


def payout_items(db: Session, payout: TeacherPayout) -> tuple[list[Payment], list[Refund]]:
    payments = db.scalars(
        select(Payment).where(Payment.payout_id == payout.id).order_by(Payment.paid_at)
    )
    refunds = db.scalars(
        select(Refund).where(Refund.payout_id == payout.id).order_by(Refund.processed_at)
    )
    return list(payments), list(refunds)
