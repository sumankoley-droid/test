"""Paying fees (Section 16.2–16.6): fee plans, checkout, verification, webhooks, refunds, GST.

Covers the Section 12 fees checklist: paid only after server verification, failed payments
can be retried, the same period cannot be paid twice, receipts match the records."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.payments.models import (
    LedgerEntry,
    LedgerEntryType,
    Payment,
    Refund,
)
from tests.factories import API, auth, register_student
from tests.payments_helpers import (
    accept_with_plan,
    captured_event,
    checkout_signature,
    one_time_due,
    pay_with_fake_gateway,
    send_webhook,
    set_fees,
    set_platform_settings,
    use_razorpay,
)


def test_fee_plan_must_exist_on_the_profile(client: TestClient, approved_teacher: dict) -> None:
    student = register_student(client)
    booking = client.post(
        f"{API}/bookings",
        json={
            "teacher_id": approved_teacher["id"],
            "subject": "Maths",
            "class_level": "10",
            "mode": "online",
            "preferred_days": ["mon"],
            "preferred_time": "5 PM",
            "start_date": "2099-01-05",
        },
        headers=auth(student),
    ).json()
    refused = client.post(
        f"{API}/bookings/{booking['id']}/accept",
        json={"fee_plan": "one_time"},
        headers=auth(approved_teacher["token"]),
    )
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "fee_not_set"

    set_fees(client, approved_teacher, one_time_fee="5000.00", per_class_fee="300.00")
    accepted = client.post(
        f"{API}/bookings/{booking['id']}/accept",
        json={"fee_plan": "one_time"},
        headers=auth(approved_teacher["token"]),
    ).json()
    assert accepted["fee_plan"] == "one_time"
    assert accepted["fee_amount"] == "5000.00"
    assert accepted["fee_options"] == {
        "monthly": "2500.00",
        "one_time": "5000.00",
        "per_class": "300.00",
    }

    # A one-time fee is due at once.
    dues = client.get(f"{API}/fees/dues", headers=auth(student)).json()["items"]
    assert len(dues) == 1
    assert dues[0]["amount"] == "5000.00" and dues[0]["status"] == "due"
    assert dues[0]["fee_plan"] == "one_time"


def test_paid_only_after_server_verification(client: TestClient, approved_teacher: dict) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)

    order = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).json()
    assert order["amount_paise"] == 500000
    assert order["prefill"]["email"] == "student@example.com"

    forged = client.post(
        f"{API}/fees/payments/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": f"pay_fake_{order['payment_id']}",
            "razorpay_signature": "made-up",
        },
        headers=auth(student),
    )
    assert forged.status_code == 400
    assert (
        client.get(f"{API}/fees/dues", headers=auth(student)).json()["items"][0]["status"] == "due"
    )

    paid = pay_with_fake_gateway(client, student, due["id"])
    assert paid["status"] == "paid"
    assert paid["amount"] == "5000.00"
    assert paid["commission_amount"] == "500.00"  # 10% default commission
    assert paid["receipt_number"].startswith("RC-")

    due_after = client.get(f"{API}/fees/dues", headers=auth(student)).json()["items"][0]
    assert due_after["status"] == "paid" and due_after["payment_id"] == paid["id"]

    # The same period cannot be paid twice.
    again = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student))
    assert again.status_code == 409

    # The receipt is a PDF named after the receipt number on record.
    receipt = client.get(f"{API}/fees/payments/{paid['id']}/receipt", headers=auth(student))
    assert receipt.status_code == 200
    assert receipt.headers["content-type"] == "application/pdf"
    assert receipt.content.startswith(b"%PDF")
    assert paid["receipt_number"] in receipt.headers["content-disposition"]

    # Both sides are told; the teacher sees the money received.
    titles = [
        n["title"]
        for n in client.get(f"{API}/notifications", headers=auth(student)).json()["items"]
    ]
    assert "Payment successful" in titles
    teacher_payments = client.get(
        f"{API}/fees/payments", headers=auth(approved_teacher["token"])
    ).json()
    assert [p["id"] for p in teacher_payments["items"]] == [paid["id"]]


def test_failed_payment_can_be_retried(client: TestClient, approved_teacher: dict) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)

    order = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).json()
    failed = client.post(
        f"{API}/fees/payments/{order['payment_id']}/failed",
        json={"reason": "Card declined"},
        headers=auth(student),
    ).json()
    assert failed["status"] == "failed" and failed["failure_reason"] == "Card declined"

    paid = pay_with_fake_gateway(client, student, due["id"])
    assert paid["status"] == "paid" and paid["id"] != order["payment_id"]
    history = client.get(f"{API}/fees/payments", headers=auth(student)).json()["items"]
    assert {p["status"] for p in history} == {"paid", "failed"}


def test_receipts_are_private(client: TestClient, approved_teacher: dict) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )

    other = register_student(client, email="other@example.com")
    assert (
        client.get(f"{API}/fees/payments/{paid['id']}/receipt", headers=auth(other)).status_code
        == 404
    )
    teacher = auth(approved_teacher["token"])
    assert (
        client.get(f"{API}/fees/payments/{paid['id']}/receipt", headers=teacher).status_code == 200
    )
    # Teachers do not pay; students do not see the finance pages.
    assert client.post(f"{API}/fees/dues/1/pay", headers=teacher).status_code == 403
    assert client.get(f"{API}/admin/finance/summary", headers=auth(student)).status_code == 403


def test_razorpay_checkout_and_webhooks(
    client: TestClient, approved_teacher: dict, db: Session, monkeypatch
) -> None:
    calls = use_razorpay(monkeypatch)
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)

    config = client.get(f"{API}/fees/config", headers=auth(student)).json()
    assert config == {"gateway": "razorpay", "key_id": "rzp_test_key", "currency": "INR"}

    order = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).json()
    assert order["gateway"] == "razorpay" and order["key_id"] == "rzp_test_key"
    assert calls[0].url.path == "/v1/orders"
    assert calls[0].headers["authorization"].startswith("Basic ")

    # A webhook with the wrong signature is refused and changes nothing.
    event = captured_event(order["order_id"], "pay_ABC", order["amount_paise"])
    assert send_webhook(client, event, secret="wrong").status_code == 400

    # The browser's report needs the gateway's signature.
    good = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": "pay_ABC",
        "razorpay_signature": checkout_signature(order["order_id"], "pay_ABC"),
    }
    paid = client.post(f"{API}/fees/payments/verify", json=good, headers=auth(student)).json()
    assert paid["status"] == "paid" and paid["gateway_payment_id"] == "pay_ABC"

    # The later webhook for the same payment is a no-op.
    repeat = send_webhook(client, event)
    assert repeat.status_code == 200 and repeat.json() == {"status": "already paid"}
    db.expire_all()
    assert len(db.scalars(select(Payment).where(Payment.status == "paid")).all()) == 1


def test_webhook_confirms_payment_and_catches_duplicates(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session, monkeypatch
) -> None:
    calls = use_razorpay(monkeypatch)
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)

    # Two checkouts for the same fee (two tabs). Both end up paid at the gateway.
    first = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).json()
    second = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).json()

    # A wrong amount is never accepted.
    wrong = send_webhook(client, captured_event(first["order_id"], "pay_1", 100))
    assert wrong.json() == {"status": "amount mismatch"}

    ok = send_webhook(
        client, captured_event(first["order_id"], "pay_1", first["amount_paise"], "card")
    )
    assert ok.json() == {"status": "ok"}
    dup = send_webhook(client, captured_event(second["order_id"], "pay_2", second["amount_paise"]))
    assert dup.json() == {"status": "ok"}

    db.expire_all()
    first_payment = db.get(Payment, first["payment_id"])
    second_payment = db.get(Payment, second["payment_id"])
    assert (
        first_payment.method == "card"
        and first_payment.teacher_profile_id == approved_teacher["id"]
    )
    # The duplicate is kept out of the teacher's earnings and queued for a refund.
    assert second_payment.status == "paid" and second_payment.teacher_profile_id is None
    refund = db.scalar(select(Refund).where(Refund.payment_id == second_payment.id))
    assert refund.status == "requested" and refund.amount == Decimal("5000.00")

    earnings = client.get(f"{API}/fees/earnings", headers=auth(approved_teacher["token"])).json()
    assert earnings["online_collected"] == "5000.00"

    processed = client.post(
        f"{API}/admin/finance/refunds/{refund.id}/process", headers=auth(admin_token)
    ).json()
    assert processed["status"] == "processed"
    assert calls[-1].url.path == "/v1/payments/pay_2/refund"
    db.expire_all()
    assert db.get(Payment, second_payment.id).status == "refunded"


def test_admin_refunds_full_and_partial(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )
    admin = auth(admin_token)
    url = f"{API}/admin/finance/payments/{paid['id']}/refund"

    assert (
        client.post(url, json={"reason": "Too much", "amount": "6000"}, headers=admin).status_code
        == 400
    )
    partial = client.post(
        url, json={"reason": "Two classes missed", "amount": "1000"}, headers=admin
    )
    assert partial.status_code == 201 and partial.json()["status"] == "processed"

    payment = client.get(f"{API}/admin/finance/payments", headers=admin).json()["items"][0]
    assert payment["status"] == "partially_refunded" and payment["refunded_amount"] == "1000.00"

    rest = client.post(url, json={"reason": "Tuition cancelled"}, headers=admin).json()
    assert rest["amount"] == "4000.00"
    payment = client.get(f"{API}/admin/finance/payments", headers=admin).json()["items"][0]
    assert payment["status"] == "refunded"
    assert client.post(url, json={"reason": "Again"}, headers=admin).status_code == 400

    # Commission is given back in proportion, and every step is in the ledger.
    earnings = client.get(f"{API}/fees/earnings", headers=auth(approved_teacher["token"])).json()
    assert earnings["online_collected"] == "0.00" and earnings["commission"] == "0.00"
    db.expire_all()
    kinds = [e.entry_type for e in db.scalars(select(LedgerEntry).order_by(LedgerEntry.id))]
    assert kinds == [
        LedgerEntryType.PAYMENT,
        LedgerEntryType.COMMISSION,
        LedgerEntryType.REFUND,
        LedgerEntryType.COMMISSION,
        LedgerEntryType.REFUND,
        LedgerEntryType.COMMISSION,
    ]
    titles = [
        n["title"]
        for n in client.get(f"{API}/notifications", headers=auth(student)).json()["items"]
    ]
    assert titles.count("Refund processed") == 2


def test_offline_payment_recorded_by_teacher(client: TestClient, approved_teacher: dict) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)
    teacher = auth(approved_teacher["token"])

    recorded = client.post(
        f"{API}/fees/dues/{due['id']}/offline-payment",
        json={"method": "cash", "reference": "Paid at home"},
        headers=teacher,
    )
    assert recorded.status_code == 201
    payment = recorded.json()
    assert payment["gateway"] == "offline" and payment["method"] == "cash"
    assert payment["status"] == "paid" and payment["receipt_number"]

    assert client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student)).status_code == 409
    again = client.post(
        f"{API}/fees/dues/{due['id']}/offline-payment", json={"method": "cash"}, headers=teacher
    )
    assert again.status_code == 409

    earnings = client.get(f"{API}/fees/earnings", headers=teacher).json()
    assert earnings["offline_collected"] == "5000.00"
    assert earnings["commission"] == "500.00"
    # The cash is with the teacher, so the commission on it is owed to the platform.
    assert earnings["pending_payout"] == "-500.00"

    # Only teachers record offline payments.
    by_student = client.post(
        f"{API}/fees/dues/{due['id']}/offline-payment",
        json={"method": "cash"},
        headers=auth(student),
    )
    assert by_student.status_code == 403


def test_gst_invoice_when_enabled(
    client: TestClient, approved_teacher: dict, admin_token: str
) -> None:
    set_platform_settings(
        client,
        admin_token,
        **{"gst.enabled": True, "gst.rate_percent": 18, "gst.gstin": "29ABCDE1234F1Z5"},
    )
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )
    assert paid["invoice_number"].startswith("INV-")

    invoice = client.get(f"{API}/fees/payments/{paid['id']}/invoice", headers=auth(student))
    assert invoice.status_code == 200 and invoice.content.startswith(b"%PDF")


def test_no_invoice_without_gst(client: TestClient, approved_teacher: dict, db: Session) -> None:
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )
    assert paid["invoice_number"] is None
    assert (
        client.get(f"{API}/fees/payments/{paid['id']}/invoice", headers=auth(student)).status_code
        == 404
    )
    db.expire_all()
    assert db.get(Payment, paid["id"]).gst_amount is None


def test_gst_amount_is_included_in_the_fee(
    client: TestClient, approved_teacher: dict, admin_token: str, db: Session
) -> None:
    set_platform_settings(client, admin_token, **{"gst.enabled": True, "gst.rate_percent": 18})
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    paid = pay_with_fake_gateway(
        client, student, one_time_due(client, student, approved_teacher)["id"]
    )
    db.expire_all()
    payment = db.get(Payment, paid["id"])
    # 5000 includes GST at 18%: taxable 4237.29, GST 762.71.
    assert payment.gst_amount == Decimal("762.71")


def test_payments_disabled(client: TestClient, approved_teacher: dict, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "payment_gateway", "none")
    set_fees(client, approved_teacher, one_time_fee="5000.00")
    student = register_student(client)
    due = one_time_due(client, student, approved_teacher)
    refused = client.post(f"{API}/fees/dues/{due['id']}/pay", headers=auth(student))
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "payments_disabled"


def test_monthly_plan_still_default(client: TestClient, approved_teacher: dict) -> None:
    student = register_student(client)
    booking = accept_with_plan(client, student, approved_teacher, "monthly")
    assert booking["fee_plan"] == "monthly" and booking["fee_amount"] == "2500.00"
    # Monthly dues come from the monthly job, not from acceptance.
    assert client.get(f"{API}/fees/dues", headers=auth(student)).json()["total"] == 0
