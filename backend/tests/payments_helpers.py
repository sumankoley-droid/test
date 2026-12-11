"""Helpers for the payments tests: dues, fake and Razorpay checkouts, signed webhooks."""

import hashlib
import hmac
import json
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.core.config import settings
from app.modules.payments import gateway
from tests.factories import API, auth, booking_payload, complete_teacher_profile

RAZORPAY_SECRET = "test_key_secret"
WEBHOOK_SECRET = "test_webhook_secret"


def set_fees(client: TestClient, teacher: dict, **fees: str) -> None:
    """Give the approved teacher extra fee plans, e.g. one_time_fee="5000.00"."""
    complete_teacher_profile(client, teacher["token"], **fees)


def accept_with_plan(
    client: TestClient, student_token: str, teacher: dict, fee_plan: str, **overrides: Any
) -> dict:
    response = client.post(
        f"{API}/bookings",
        json=booking_payload(teacher["id"], **overrides),
        headers=auth(student_token),
    )
    assert response.status_code == 201, response.text
    response = client.post(
        f"{API}/bookings/{response.json()['id']}/accept",
        json={"fee_plan": fee_plan},
        headers=auth(teacher["token"]),
    )
    assert response.status_code == 200, response.text
    return response.json()


def one_time_due(client: TestClient, student_token: str, teacher: dict) -> dict:
    """A teacher with a one-time fee accepts a booking: the due exists straight away."""
    accept_with_plan(client, student_token, teacher, "one_time")
    dues = client.get(f"{API}/fees/dues", headers=auth(student_token)).json()["items"]
    open_dues = [d for d in dues if d["status"] != "paid"]
    assert open_dues, dues
    return open_dues[0]


def pay_with_fake_gateway(client: TestClient, student_token: str, due_id: int) -> dict:
    order = client.post(f"{API}/fees/dues/{due_id}/pay", headers=auth(student_token))
    assert order.status_code == 200, order.text
    order = order.json()
    assert order["gateway"] == "fake"
    paid = client.post(
        f"{API}/fees/payments/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": f"pay_fake_{order['payment_id']}",
            "razorpay_signature": "fake-signature",
        },
        headers=auth(student_token),
    )
    assert paid.status_code == 200, paid.text
    return paid.json()


def use_razorpay(monkeypatch) -> list[httpx.Request]:  # noqa: ANN001
    """Switch to Razorpay with a mocked API. Returns the list of requests it received."""
    monkeypatch.setattr(settings, "payment_gateway", "razorpay")
    monkeypatch.setattr(settings, "razorpay_key_id", "rzp_test_key")
    monkeypatch.setattr(settings, "razorpay_key_secret", RAZORPAY_SECRET)
    monkeypatch.setattr(settings, "razorpay_webhook_secret", WEBHOOK_SECRET)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        body = json.loads(request.content or b"{}")
        if request.url.path == "/v1/orders":
            return httpx.Response(
                200,
                json={"id": f"order_{len(requests)}", "amount": body["amount"], "currency": "INR"},
            )
        if request.url.path.endswith("/refund"):
            return httpx.Response(
                200,
                json={
                    "id": f"rfnd_{len(requests)}",
                    "status": "processed",
                    "amount": body["amount"],
                },
            )
        return httpx.Response(404, json={"error": {"description": "not found"}})

    monkeypatch.setattr(gateway, "HTTP_TRANSPORT", httpx.MockTransport(handler))
    return requests


def checkout_signature(order_id: str, payment_id: str) -> str:
    message = f"{order_id}|{payment_id}".encode()
    return hmac.new(RAZORPAY_SECRET.encode(), message, hashlib.sha256).hexdigest()


def send_webhook(client: TestClient, event: dict, secret: str = WEBHOOK_SECRET) -> httpx.Response:
    body = json.dumps(event).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post(
        f"{API}/fees/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": signature, "Content-Type": "application/json"},
    )


def captured_event(order_id: str, payment_id: str, amount_paise: int, method: str = "upi") -> dict:
    return {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": payment_id,
                    "order_id": order_id,
                    "amount": amount_paise,
                    "method": method,
                    "status": "captured",
                }
            }
        },
    }


def set_platform_settings(client: TestClient, admin_token: str, **values: Any) -> None:
    """set_platform_settings(client, token, **{"fees.late_fee": 200})"""
    response = client.put(
        f"{API}/admin/settings", json={"values": values}, headers=auth(admin_token)
    )
    assert response.status_code == 200, response.text
