import type { FeePlan, Payment } from "@/types/payments";

export const METHOD_LABEL: Record<string, string> = {
  upi: "UPI",
  card: "Card",
  netbanking: "Net banking",
  wallet: "Wallet",
  cash: "Cash",
  bank_transfer: "Bank transfer",
};

export const PLAN_LABEL: Record<FeePlan, string> = {
  monthly: "Monthly",
  one_time: "One-time",
  per_class: "Per class",
};

/** How the money came in: online through the gateway, or paid to the teacher directly. */
export function channelLabel(payment: Payment): string {
  const method = payment.method ? METHOD_LABEL[payment.method] : null;
  if (payment.gateway === "offline") return `${method ?? "Offline"}, to the teacher`;
  if (payment.gateway === "fake") return "Test payment";
  return method ? `Online, ${method}` : "Online";
}

export function receiptUrl(paymentId: number): string {
  return `/api/v1/fees/payments/${paymentId}/receipt`;
}

export function invoiceUrl(paymentId: number): string {
  return `/api/v1/fees/payments/${paymentId}/invoice`;
}
