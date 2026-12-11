"""Teacher earnings, bank details, payouts (Section 16.7) and the admin finance views (16.8)."""

import io
from decimal import Decimal

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.payments.models import LedgerEntry, LedgerEntryType, TeacherBankDetail
from tests.factories import API, auth, make_approved_teacher, register_student
from tests.payments_helpers import one_time_due, pay_with_fake_gateway, set_fees

BANK = {"account_holder": "Ravi Sen", "account_number": "123456789012", "ifsc": "sbin0001234"}


def _earn_online_and_cash(client: TestClient, teacher: dict) -> None:
    """Rs 5000 paid online and Rs 5000 paid in cash, at 10% commission."""
    set_fees(client, teacher, one_time_fee="5000.00")
    online_student = register_student(client, email="online@example.com")
    pay_with_fake_gateway(
        client, online_student, one_time_due(client, online_student, teacher)["id"]
    )
    cash_student = register_student(client, email="cash@example.com")
    due = one_time_due(client, cash_student, teacher)
    response = client.post(
        f"{API}/fees/dues/{due['id']}/offline-payment",
        json={"method": "bank_transfer", "reference": "UTR 1234"},
        headers=auth(teacher["token"]),
    )
    assert response.status_code == 201, response.text


def test_bank_details_are_encrypted_masked_and_verified(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    teacher = auth(approved_teacher["token"])
    assert client.get(f"{API}/fees/bank-details", headers=teacher).json() is None

    half = client.put(
        f"{API}/fees/bank-details",
        json={"account_holder": "Ravi Sen", "account_number": "123456789012"},
        headers=teacher,
    )
    assert half.status_code == 422  # an account number needs an IFSC

    saved = client.put(f"{API}/fees/bank-details", json=BANK, headers=teacher).json()
    assert saved["account_number_masked"] == "********9012"
    assert saved["ifsc"] == "SBIN0001234" and saved["verification_status"] == "pending"
    stored = db.scalar(select(TeacherBankDetail))
    assert "123456789012" not in (stored.account_number_encrypted or "")

    admin = auth(admin_token)
    queue = client.get(f"{API}/admin/finance/bank-details?status=pending", headers=admin).json()
    assert [d["account_number"] for d in queue] == ["123456789012"]

    rejected = client.post(
        f"{API}/admin/finance/bank-details/{queue[0]['id']}/reject",
        json={"reason": "Name does not match the bank"},
        headers=admin,
    ).json()
    assert rejected["verification_status"] == "rejected"
    mine = client.get(f"{API}/fees/bank-details", headers=teacher).json()
    assert mine["rejection_reason"] == "Name does not match the bank"

    client.put(
        f"{API}/fees/bank-details",
        json={"account_holder": "Ravi Sen", "upi_id": "ravi@okaxis"},
        headers=teacher,
    )
    verified = client.post(
        f"{API}/admin/finance/bank-details/{queue[0]['id']}/verify", headers=admin
    ).json()
    assert verified["verification_status"] == "verified" and verified["upi_id"] == "ravi@okaxis"
    assert (
        client.get(f"{API}/fees/bank-details", headers=teacher).json()["upi_id_masked"]
        == "ra**@okaxis"
    )


def test_earnings_and_payout_lifecycle(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    _earn_online_and_cash(client, approved_teacher)
    teacher, admin = auth(approved_teacher["token"]), auth(admin_token)

    earnings = client.get(f"{API}/fees/earnings", headers=teacher).json()
    assert earnings == {
        "commission_rate": "10.00",
        "gross_collected": "10000.00",
        "online_collected": "5000.00",
        "offline_collected": "5000.00",
        "commission": "1000.00",
        "net_earnings": "9000.00",
        "paid_out": "0.00",
        "payout_in_progress": "0.00",
        "pending_payout": "4000.00",  # online 5000 - commission on both payments
    }

    no_bank = client.post(
        f"{API}/admin/finance/payouts", json={"teacher_id": approved_teacher["id"]}, headers=admin
    )
    assert no_bank.status_code == 400 and no_bank.json()["error"]["code"] == "bank_not_verified"

    client.put(f"{API}/fees/bank-details", json=BANK, headers=teacher)
    detail_id = client.get(f"{API}/admin/finance/bank-details", headers=admin).json()[0]["id"]
    client.post(f"{API}/admin/finance/bank-details/{detail_id}/verify", headers=admin)

    pending = client.get(f"{API}/admin/finance/payouts/pending", headers=admin).json()
    assert pending == [
        {
            "teacher_id": approved_teacher["id"],
            "teacher_name": "Ravi Sen",
            "gross_amount": "10000.00",
            "commission_amount": "1000.00",
            "offline_amount": "5000.00",
            "net_amount": "4000.00",
            "items": 2,
            "bank_verified": True,
        }
    ]

    payout = client.post(
        f"{API}/admin/finance/payouts", json={"teacher_id": approved_teacher["id"]}, headers=admin
    )
    assert payout.status_code == 201
    payout = payout.json()
    assert payout["net_amount"] == "4000.00" and payout["status"] == "pending"
    assert (
        client.get(f"{API}/fees/earnings", headers=teacher).json()["payout_in_progress"]
        == "4000.00"
    )
    assert client.get(f"{API}/admin/finance/payouts/pending", headers=admin).json() == []

    # Cancelling puts everything back for the next payout.
    cancelled = client.post(
        f"{API}/admin/finance/payouts/{payout['id']}/cancel",
        json={"reason": "Wrong account"},
        headers=admin,
    ).json()
    assert cancelled["status"] == "failed"
    assert (
        client.get(f"{API}/admin/finance/payouts/pending", headers=admin).json()[0]["net_amount"]
        == "4000.00"
    )

    payout = client.post(
        f"{API}/admin/finance/payouts", json={"teacher_id": approved_teacher["id"]}, headers=admin
    ).json()
    paid = client.post(
        f"{API}/admin/finance/payouts/{payout['id']}/mark-paid",
        json={"reference": "UTR998877"},
        headers=admin,
    ).json()
    assert paid["status"] == "paid" and paid["payout_reference"] == "UTR998877"
    assert (
        client.post(
            f"{API}/admin/finance/payouts/{payout['id']}/mark-paid",
            json={"reference": "UTR998877"},
            headers=admin,
        ).status_code
        == 400
    )

    earnings = client.get(f"{API}/fees/earnings", headers=teacher).json()
    assert earnings["paid_out"] == "4000.00" and earnings["pending_payout"] == "0.00"
    payouts = client.get(f"{API}/fees/payouts", headers=teacher).json()["items"]
    assert [p["status"] for p in payouts] == ["paid", "failed"]
    db.expire_all()
    payout_entries = db.scalars(
        select(LedgerEntry).where(LedgerEntry.entry_type == LedgerEntryType.PAYOUT)
    ).all()
    assert [e.amount for e in payout_entries] == [Decimal("-4000.00")]

    statement = client.get(f"{API}/fees/payouts/{payout['id']}/statement", headers=teacher)
    assert statement.status_code == 200 and statement.content.startswith(b"%PDF")
    other = make_approved_teacher(client, admin_token)
    assert (
        client.get(
            f"{API}/fees/payouts/{payout['id']}/statement", headers=auth(other["token"])
        ).status_code
        == 404
    )


def test_refund_after_payout_is_deducted_next_time(
    client: TestClient, approved_teacher: dict, admin_token: str
) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )
    teacher, admin = auth(approved_teacher["token"]), auth(admin_token)
    client.put(f"{API}/fees/bank-details", json=BANK, headers=teacher)
    detail_id = client.get(f"{API}/admin/finance/bank-details", headers=admin).json()[0]["id"]
    client.post(f"{API}/admin/finance/bank-details/{detail_id}/verify", headers=admin)

    payout = client.post(
        f"{API}/admin/finance/payouts", json={"teacher_id": approved_teacher["id"]}, headers=admin
    ).json()
    assert payout["net_amount"] == "4500.00"
    client.post(
        f"{API}/admin/finance/payouts/{payout['id']}/mark-paid",
        json={"reference": "UTR1"},
        headers=admin,
    )

    client.post(
        f"{API}/admin/finance/payments/{paid['id']}/refund",
        json={"amount": "1000", "reason": "Missed classes"},
        headers=admin,
    )
    # The teacher already received their share of the refunded 1000: 900 is owed back.
    assert client.get(f"{API}/fees/earnings", headers=teacher).json()["pending_payout"] == "-900.00"
    owed = client.post(
        f"{API}/admin/finance/payouts", json={"teacher_id": approved_teacher["id"]}, headers=admin
    )
    assert owed.status_code == 400 and owed.json()["error"]["code"] == "nothing_to_pay"


def test_admin_finance_summary_lists_and_export(
    client: TestClient, approved_teacher: dict, admin_token: str
) -> None:
    _earn_online_and_cash(client, approved_teacher)
    student = register_student(client, email="unpaid@example.com")
    one_time_due(client, student, approved_teacher)  # Rs 5000 still due
    admin = auth(admin_token)

    summary = client.get(f"{API}/admin/finance/summary", headers=admin).json()
    assert summary["total_revenue"] == "10000.00"
    assert summary["online_revenue"] == "5000.00" and summary["offline_revenue"] == "5000.00"
    assert summary["commission_earned"] == "1000.00"
    assert summary["pending_dues"] == "5000.00" and summary["overdue_amount"] == "0.00"
    assert summary["payments_count"] == 2

    assert (
        client.get(f"{API}/admin/finance/summary?month=2026-13", headers=admin).status_code == 422
    )
    assert (
        client.get(f"{API}/admin/finance/summary?month=1999-01", headers=admin).json()[
            "payments_count"
        ]
        == 0
    )

    offline = client.get(f"{API}/admin/finance/payments?channel=offline", headers=admin).json()
    assert [p["method"] for p in offline["items"]] == ["bank_transfer"]
    by_teacher = client.get(
        f"{API}/admin/finance/payments?teacher_id={approved_teacher['id']}", headers=admin
    ).json()
    assert by_teacher["total"] == 2
    by_email = client.get(f"{API}/admin/finance/payments?q=cash@", headers=admin).json()
    assert [p["method"] for p in by_email["items"]] == ["bank_transfer"]
    by_teacher_name = client.get(f"{API}/admin/finance/payments?q=Ravi", headers=admin).json()
    assert by_teacher_name["total"] == 2
    dues = client.get(f"{API}/admin/finance/dues?status=due", headers=admin).json()
    assert [d["student_name"] for d in dues["items"]] == ["Asha Roy"]

    export = client.get(f"{API}/admin/finance/payments/export", headers=admin)
    assert export.status_code == 200
    assert export.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    sheet = load_workbook(io.BytesIO(export.content)).active
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0][0] == "Receipt" and len(rows) == 3
    assert {row[8] for row in rows[1:]} == {"fake", "offline"}
