"""Payment gateways (Section 16.3). Razorpay in production; "fake" for development and tests.

The rule that matters: a payment is marked Paid only after the gateway's confirmation is
verified on the server (a checkout signature or a signed webhook), never on the browser's word.
"""

import hashlib
import hmac
import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

import httpx

from app.core.config import settings
from app.core.exceptions import RuleViolation

logger = logging.getLogger(__name__)

RAZORPAY_API = "https://api.razorpay.com/v1"
# Tests replace this with httpx.MockTransport so no request leaves the machine.
HTTP_TRANSPORT: httpx.BaseTransport | None = None


class GatewayError(RuleViolation):
    code = "payment_gateway"


@dataclass(frozen=True)
class GatewayOrder:
    order_id: str
    amount_paise: int
    currency: str


@dataclass(frozen=True)
class GatewayRefund:
    refund_id: str
    processed: bool  # False while the gateway is still processing it (confirmed by webhook)


class PaymentGateway(Protocol):
    name: str
    key_id: str | None

    def create_order(
        self, *, amount: Decimal, receipt: str, notes: dict[str, str]
    ) -> GatewayOrder: ...

    def verify_checkout(self, *, order_id: str, payment_id: str, signature: str) -> bool: ...

    def verify_webhook(self, body: bytes, signature: str) -> bool: ...

    def refund(
        self, *, payment_id: str, amount: Decimal, notes: dict[str, str]
    ) -> GatewayRefund: ...


def to_paise(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def _hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


class RazorpayGateway:
    name = "razorpay"

    def __init__(self, key_id: str, key_secret: str, webhook_secret: str | None) -> None:
        self.key_id = key_id
        self._key_secret = key_secret
        self._webhook_secret = webhook_secret

    def _post(self, path: str, payload: dict) -> dict:
        try:
            with httpx.Client(
                base_url=RAZORPAY_API,
                auth=(self.key_id, self._key_secret),
                timeout=20,
                transport=HTTP_TRANSPORT,
            ) as client:
                response = client.post(path, json=payload)
        except httpx.HTTPError as exc:
            logger.warning("Razorpay request %s failed: %s", path, exc)
            raise GatewayError("Could not reach the payment gateway. Please try again.") from None
        if response.status_code >= 400:
            try:
                detail = response.json().get("error", {}).get("description", "")
            except ValueError:
                detail = ""
            logger.warning("Razorpay %s returned %s: %s", path, response.status_code, response.text)
            raise GatewayError(f"The payment gateway refused the request. {detail}".strip())
        return response.json()

    def create_order(self, *, amount: Decimal, receipt: str, notes: dict[str, str]) -> GatewayOrder:
        data = self._post(
            "/orders",
            {
                "amount": to_paise(amount),
                "currency": "INR",
                "receipt": receipt[:40],
                "notes": notes,
            },
        )
        return GatewayOrder(
            order_id=data["id"], amount_paise=data["amount"], currency=data["currency"]
        )

    def verify_checkout(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        expected = _hmac_hex(self._key_secret, f"{order_id}|{payment_id}".encode())
        return hmac.compare_digest(expected, signature)

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        if not self._webhook_secret:
            return False
        return hmac.compare_digest(_hmac_hex(self._webhook_secret, body), signature)

    def refund(self, *, payment_id: str, amount: Decimal, notes: dict[str, str]) -> GatewayRefund:
        data = self._post(
            f"/payments/{payment_id}/refund", {"amount": to_paise(amount), "notes": notes}
        )
        return GatewayRefund(refund_id=data["id"], processed=data.get("status") == "processed")


class FakeGateway:
    """Confirms payments without money moving. Refused in production (see core/config.py)."""

    name = "fake"
    key_id = None
    SIGNATURE = "fake-signature"
    WEBHOOK_SECRET = "fake-webhook-secret"

    def create_order(self, *, amount: Decimal, receipt: str, notes: dict[str, str]) -> GatewayOrder:
        return GatewayOrder(f"order_fake_{uuid.uuid4().hex[:16]}", to_paise(amount), "INR")

    def verify_checkout(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        return signature == self.SIGNATURE and payment_id.startswith("pay_fake_")

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        return hmac.compare_digest(_hmac_hex(self.WEBHOOK_SECRET, body), signature)

    def refund(self, *, payment_id: str, amount: Decimal, notes: dict[str, str]) -> GatewayRefund:
        return GatewayRefund(f"rfnd_fake_{uuid.uuid4().hex[:16]}", processed=True)


def gateway_for(name: str) -> PaymentGateway:
    """The gateway that handled (or will handle) a payment."""
    if name == "razorpay":
        if not (settings.razorpay_key_id and settings.razorpay_key_secret):
            raise GatewayError("Razorpay is not configured (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET)")
        return RazorpayGateway(
            settings.razorpay_key_id, settings.razorpay_key_secret, settings.razorpay_webhook_secret
        )
    if name == "fake" and not settings.is_production:
        return FakeGateway()
    raise GatewayError(f"The payment gateway '{name}' is not available")


def active_gateway() -> PaymentGateway:
    """The gateway new payments go through (PAYMENT_GATEWAY)."""
    if settings.payment_gateway == "none":
        raise GatewayError(
            "Online payment is not available. Pay your teacher directly and ask them to record it.",
            code="payments_disabled",
        )
    return gateway_for(settings.payment_gateway)
