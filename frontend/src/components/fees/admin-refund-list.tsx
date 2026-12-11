"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime, formatINR } from "@/lib/format";
import type { Refund } from "@/types/payments";

import { FeeBadge } from "./fee-badge";

/** Refunds, with Process / Reject for requested ones (e.g. a fee paid twice). */
export function AdminRefundList({ refunds }: { refunds: Refund[] }) {
  if (refunds.length === 0) return <EmptyState title="No refunds in this list" />;
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
      {refunds.map((refund) => (
        <li key={refund.id}>
          <RefundRow refund={refund} />
        </li>
      ))}
    </ul>
  );
}

function RefundRow({ refund }: { refund: Refund }) {
  const router = useRouter();
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function act(action: "process" | "reject") {
    if (action === "reject" && reason.trim().length < 3) {
      setError("Give a reason (the student sees it).");
      return;
    }
    if (action === "process" && !window.confirm(`Send ${formatINR(refund.amount)} back to ${refund.student_name}?`)) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/finance/refunds/${refund.id}/${action}`, {
        method: "POST",
        json: action === "reject" ? { reason: reason.trim() } : undefined,
      });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-medium">
            {formatINR(refund.amount)} <span className="font-normal text-slate-600">to {refund.student_name}</span>
          </p>
          <p className="text-sm text-slate-600">{refund.reason}</p>
          <p className="text-xs text-slate-500">
            Payment {refund.receipt_number ?? refund.payment_id}
            {refund.teacher_name && ` · ${refund.teacher_name}`} · {refund.gateway === "offline" ? "paid offline" : "online"} ·
            requested {formatDateTime(refund.created_at)}
            {refund.processed_at && ` · processed ${formatDateTime(refund.processed_at)}`}
          </p>
          {refund.note && <p className="text-xs text-slate-500">{refund.note}</p>}
        </div>
        <FeeBadge status={refund.status} />
      </div>
      {error && <Alert>{error}</Alert>}
      {refund.status === "requested" && (
        <div className="grid gap-2 sm:grid-cols-[auto_1fr_auto]">
          <Button disabled={busy} onClick={() => act("process")}>
            Process refund
          </Button>
          <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={255} placeholder="Reason, if rejecting" aria-label="Reason for rejecting" />
          <Button variant="secondary" disabled={busy} onClick={() => act("reject")}>
            Reject
          </Button>
        </div>
      )}
    </div>
  );
}
