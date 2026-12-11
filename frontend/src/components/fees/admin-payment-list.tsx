"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime, formatINR } from "@/lib/format";
import type { Payment } from "@/types/payments";

import { FeeBadge } from "./fee-badge";
import { channelLabel, invoiceUrl, receiptUrl } from "./labels";

/** All payments for the admin, with a refund action on paid ones (Section 16.6). */
export function AdminPaymentList({ payments }: { payments: Payment[] }) {
  if (payments.length === 0) return <EmptyState title="No payments match these filters" />;
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
      {payments.map((payment) => (
        <li key={payment.id}>
          <PaymentRow payment={payment} />
        </li>
      ))}
    </ul>
  );
}

function PaymentRow({ payment }: { payment: Payment }) {
  const router = useRouter();
  const [refunding, setRefunding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const refundable =
    (payment.status === "paid" || payment.status === "partially_refunded") &&
    Number(payment.amount) > Number(payment.refunded_amount);

  async function refund(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = String(form.get("amount") ?? "").trim();
    const label = amount ? formatINR(amount) : "the full remaining amount";
    if (!window.confirm(`Refund ${label} to ${payment.student_name}? This cannot be undone.`)) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/finance/payments/${payment.id}/refund`, {
        method: "POST",
        json: { amount: amount || null, reason: form.get("reason") },
      });
      setRefunding(false);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium">
            {formatINR(payment.amount)}{" "}
            <span className="font-normal text-slate-600">
              from {payment.student_name}
              {payment.teacher_name && ` to ${payment.teacher_name}`}
            </span>
          </p>
          <p className="text-sm text-slate-600">
            {payment.description ?? "Fee"} · {channelLabel(payment)} · {formatDateTime(payment.paid_at ?? payment.created_at)}
          </p>
          <p className="text-xs text-slate-500">
            {payment.receipt_number ?? "No receipt"}
            {payment.gateway_payment_id && ` · ${payment.gateway_payment_id}`}
            {Number(payment.commission_amount) > 0 && ` · commission ${formatINR(payment.commission_amount)}`}
            {Number(payment.refunded_amount) > 0 && ` · refunded ${formatINR(payment.refunded_amount)}`}
          </p>
          {payment.note && <p className="text-xs text-amber-800">{payment.note}</p>}
          {payment.failure_reason && <p className="text-xs text-red-700">{payment.failure_reason}</p>}
        </div>
        <div className="flex items-center gap-3 text-sm">
          {payment.receipt_number && (
            <a href={receiptUrl(payment.id)} target="_blank" rel="noreferrer" className="text-brand-700 underline">
              Receipt
            </a>
          )}
          {payment.invoice_number && (
            <a href={invoiceUrl(payment.id)} target="_blank" rel="noreferrer" className="text-brand-700 underline">
              Invoice
            </a>
          )}
          <FeeBadge status={payment.status} />
        </div>
      </div>
      {error && <Alert>{error}</Alert>}
      {refundable &&
        (refunding ? (
          <form onSubmit={refund} className="grid gap-2 rounded-lg bg-slate-50 p-3 sm:grid-cols-[140px_1fr_auto_auto]">
            <Input name="amount" type="number" min={0.01} step="0.01" placeholder="Full amount" aria-label="Refund amount" />
            <Input name="reason" required minLength={3} maxLength={500} placeholder="Reason (the student sees it)" aria-label="Reason" />
            <Button type="submit" variant="danger" disabled={busy}>
              Refund
            </Button>
            <Button variant="ghost" onClick={() => setRefunding(false)} disabled={busy}>
              Cancel
            </Button>
          </form>
        ) : (
          <Button variant="secondary" onClick={() => setRefunding(true)}>
            Refund…
          </Button>
        ))}
    </div>
  );
}
