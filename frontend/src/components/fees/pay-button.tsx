"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, ApiError, errorMessage } from "@/lib/api/client";
import { formatINR } from "@/lib/format";
import type { CheckoutOrder, FeeDue, Payment, PaymentConfig } from "@/types/payments";

type CheckoutSuccess = {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
};
type CheckoutFailure = { error?: { description?: string } };
type RazorpayCheckout = {
  open: () => void;
  on: (event: "payment.failed", handler: (response: CheckoutFailure) => void) => void;
};

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => RazorpayCheckout;
  }
}

function loadCheckoutScript(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Could not open the payment window. Check your connection."));
    document.body.appendChild(script);
  });
}

function message(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : errorMessage(error);
}

/**
 * Pay Now for one fee. The server creates the order and marks the fee paid only after it
 * verifies the gateway's signature; the browser never decides that a payment succeeded.
 */
export function PayButton({ due, config }: { due: FeeDue; config: PaymentConfig }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testOrder, setTestOrder] = useState<CheckoutOrder | null>(null);

  if (config.gateway === "none") return null;

  async function confirm(result: CheckoutSuccess) {
    await api<Payment>("/fees/payments/verify", { method: "POST", json: result });
    router.refresh();
  }

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const order = await api<CheckoutOrder>(`/fees/dues/${due.id}/pay`, { method: "POST" });
      if (order.gateway === "fake") {
        setTestOrder(order);
        setBusy(false);
        return;
      }
      await loadCheckoutScript();
      const Razorpay = window.Razorpay;
      if (!Razorpay) throw new Error("Could not open the payment window.");
      const checkout = new Razorpay({
        key: order.key_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: order.name,
        description: order.description,
        order_id: order.order_id,
        prefill: order.prefill,
        theme: { color: "#2557d6" },
        handler: (result: CheckoutSuccess) => {
          confirm(result)
            .catch((err) => setError(message(err)))
            .finally(() => setBusy(false));
        },
        modal: { ondismiss: () => setBusy(false) },
      });
      checkout.on("payment.failed", (response) => {
        const reason = response.error?.description ?? "The payment did not go through";
        void api(`/fees/payments/${order.payment_id}/failed`, { method: "POST", json: { reason } }).catch(
          () => undefined,
        );
        setError(`${reason}. You can try again.`);
      });
      checkout.open();
    } catch (err) {
      setError(message(err));
      setBusy(false);
    }
  }

  async function simulate(success: boolean) {
    if (!testOrder) return;
    setBusy(true);
    setError(null);
    try {
      if (success) {
        await confirm({
          razorpay_order_id: testOrder.order_id,
          razorpay_payment_id: `pay_fake_${testOrder.payment_id}`,
          razorpay_signature: "fake-signature",
        });
      } else {
        await api(`/fees/payments/${testOrder.payment_id}/failed`, {
          method: "POST",
          json: { reason: "Simulated failure (development)" },
        });
        setError("The payment failed. You can try again.");
      }
      setTestOrder(null);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      {error && <Alert>{error}</Alert>}
      {testOrder ? (
        <div className="space-y-2 rounded-lg border border-dashed border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-medium">Development mode: no money is charged</p>
          <p>The payment gateway is set to &quot;fake&quot;. Choose what the gateway should report.</p>
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy} onClick={() => simulate(true)}>
              Simulate payment (development)
            </Button>
            <Button variant="secondary" disabled={busy} onClick={() => simulate(false)}>
              Simulate a failed payment
            </Button>
          </div>
        </div>
      ) : (
        <Button disabled={busy} onClick={start}>
          {busy ? "Opening payment…" : `Pay ${formatINR(due.total)}`}
        </Button>
      )}
    </div>
  );
}
