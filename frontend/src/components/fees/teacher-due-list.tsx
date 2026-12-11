"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDay, formatINR } from "@/lib/format";
import type { FeeDue } from "@/types/payments";

import { FeeBadge } from "./fee-badge";
import { receiptUrl } from "./labels";

/** The teacher's students' fees, with "received offline" for cash and bank transfers. */
export function TeacherDueList({ dues }: { dues: FeeDue[] }) {
  if (dues.length === 0) {
    return <EmptyState title="No fees yet">Fees appear once you accept bookings.</EmptyState>;
  }
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
      {dues.map((due) => (
        <li key={due.id} className="space-y-3 p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="font-medium">
                {due.student_name} <span className="font-normal text-slate-600">· {due.description}</span>
              </p>
              <p className="text-sm text-slate-600">
                {formatINR(due.total)}
                {Number(due.late_fee) > 0 && ` (incl. late fee ${formatINR(due.late_fee)})`} · due{" "}
                {formatDay(due.due_date)}
              </p>
            </div>
            <div className="flex items-center gap-3">
              {due.payment_id && (
                <a href={receiptUrl(due.payment_id)} target="_blank" rel="noreferrer" className="text-sm text-brand-700 underline">
                  Receipt
                </a>
              )}
              <FeeBadge status={due.status} />
            </div>
          </div>
          {due.status !== "paid" && <RecordOfflinePayment due={due} />}
        </li>
      ))}
    </ul>
  );
}

function RecordOfflinePayment({ due }: { due: FeeDue }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (!window.confirm(`Record ${formatINR(due.total)} received from ${due.student_name}?`)) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/fees/dues/${due.id}/offline-payment`, {
        method: "POST",
        json: { method: form.get("method"), reference: form.get("reference") || null },
      });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <Button variant="secondary" onClick={() => setOpen(true)}>
        Received cash or bank transfer
      </Button>
    );
  }
  return (
    <form onSubmit={onSubmit} className="space-y-2 rounded-lg bg-slate-50 p-3">
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-2 sm:grid-cols-[160px_1fr_auto_auto]">
        <Select name="method" defaultValue="cash" aria-label="How it was paid">
          <option value="cash">Cash</option>
          <option value="bank_transfer">Bank transfer</option>
        </Select>
        <Input name="reference" maxLength={100} placeholder="Reference (optional)" aria-label="Reference" />
        <Button type="submit" disabled={busy}>
          Record payment
        </Button>
        <Button variant="ghost" onClick={() => setOpen(false)} disabled={busy}>
          Cancel
        </Button>
      </div>
      <p className="text-xs text-slate-500">
        The student gets a receipt. The platform commission on it is deducted from your next payout.
      </p>
    </form>
  );
}
