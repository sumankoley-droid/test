"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate, formatDay, formatINR } from "@/lib/format";
import type { BankDetailsAdmin, PendingPayout, Payout } from "@/types/payments";

import { FeeBadge } from "./fee-badge";
import { statementUrl } from "./payout-table";

function useAction() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(path: string, json?: object) {
    setBusy(true);
    setError(null);
    try {
      await api(path, { method: "POST", json });
      router.refresh();
      return true;
    } catch (err) {
      setError(errorMessage(err));
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, setError, run };
}

/** Bank details waiting for verification (payouts need verified details). */
export function BankDetailsQueue({ details }: { details: BankDetailsAdmin[] }) {
  if (details.length === 0) return <EmptyState title="No bank details waiting for verification" />;
  return (
    <ul className="space-y-3">
      {details.map((detail) => (
        <li key={detail.id}>
          <BankDetailsReview detail={detail} />
        </li>
      ))}
    </ul>
  );
}

function BankDetailsReview({ detail }: { detail: BankDetailsAdmin }) {
  const { busy, error, setError, run } = useAction();
  const [reason, setReason] = useState("");

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">{detail.teacher_name}</p>
          <p className="text-sm text-slate-600">
            {detail.account_holder}
            {detail.account_number && ` · A/c ${detail.account_number} · ${detail.ifsc}`}
            {detail.upi_id && ` · UPI ${detail.upi_id}`}
          </p>
          <p className="text-xs text-slate-500">Changed {formatDate(detail.updated_at)}</p>
        </div>
        <FeeBadge status={detail.verification_status} />
      </div>
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-2 sm:grid-cols-[auto_1fr_auto]">
        <Button disabled={busy} onClick={() => run(`/admin/finance/bank-details/${detail.id}/verify`)}>
          Verify
        </Button>
        <Input
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          maxLength={255}
          placeholder="Reason, if rejecting (the teacher sees it)"
          aria-label="Reason for rejecting"
        />
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() =>
            reason.trim().length < 3
              ? setError("Give a reason for the teacher.")
              : run(`/admin/finance/bank-details/${detail.id}/reject`, { reason: reason.trim() })
          }
        >
          Reject
        </Button>
      </div>
    </Card>
  );
}

/** What each teacher would be paid if a payout were created now. */
export function PendingPayoutList({ pending }: { pending: PendingPayout[] }) {
  const { busy, error, run } = useAction();
  if (pending.length === 0) return <EmptyState title="Nothing waiting to be paid out" />;
  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
            <tr>
              <th className="px-4 py-3">Teacher</th>
              <th className="px-4 py-3 text-right">Collected</th>
              <th className="px-4 py-3 text-right">Commission</th>
              <th className="px-4 py-3 text-right">Received offline</th>
              <th className="px-4 py-3 text-right">To pay</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {pending.map((row) => {
              const amount = Number(row.net_amount);
              return (
                <tr key={row.teacher_id}>
                  <td className="px-4 py-3 font-medium">
                    {row.teacher_name}
                    <p className="text-xs font-normal text-slate-500">{row.items} payments and refunds</p>
                  </td>
                  <td className="px-4 py-3 text-right">{formatINR(row.gross_amount)}</td>
                  <td className="px-4 py-3 text-right">{formatINR(row.commission_amount)}</td>
                  <td className="px-4 py-3 text-right">{formatINR(row.offline_amount)}</td>
                  <td className={`px-4 py-3 text-right font-semibold ${amount < 0 ? "text-red-700" : ""}`}>
                    {formatINR(row.net_amount)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {amount <= 0 ? (
                      <span className="text-xs text-slate-500">
                        {amount < 0 ? "Owes commission on cash payments" : "Nothing to pay"}
                      </span>
                    ) : !row.bank_verified ? (
                      <span className="text-xs text-amber-800">Bank details not verified</span>
                    ) : (
                      <Button
                        disabled={busy}
                        onClick={() =>
                          window.confirm(`Create a payout of ${formatINR(row.net_amount)} for ${row.teacher_name}?`) &&
                          run("/admin/finance/payouts", { teacher_id: row.teacher_id })
                        }
                      >
                        Create payout
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Payouts: send the money from the bank, then record the transfer reference here. */
export function AdminPayoutList({ payouts }: { payouts: Payout[] }) {
  if (payouts.length === 0) return <EmptyState title="No payouts yet" />;
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
      {payouts.map((payout) => (
        <li key={payout.id}>
          <PayoutRow payout={payout} />
        </li>
      ))}
    </ul>
  );
}

function PayoutRow({ payout }: { payout: Payout }) {
  const { busy, error, setError, run } = useAction();
  const [text, setText] = useState("");
  const open = payout.status === "pending" || payout.status === "processing";

  return (
    <div className="space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-medium">
            {formatINR(payout.net_amount)} <span className="font-normal text-slate-600">to {payout.teacher_name}</span>
          </p>
          <p className="text-sm text-slate-600">
            {formatDay(payout.period_start)} – {formatDay(payout.period_end)} · collected {formatINR(payout.gross_amount)} ·
            commission {formatINR(payout.commission_amount)} · offline {formatINR(payout.offline_amount)}
          </p>
          {payout.payout_reference && <p className="text-xs text-slate-500">Reference {payout.payout_reference}</p>}
          {payout.note && <p className="text-xs text-slate-500">{payout.note}</p>}
        </div>
        <div className="flex items-center gap-3 text-sm">
          <a href={statementUrl(payout.id)} target="_blank" rel="noreferrer" className="text-brand-700 underline">
            Statement
          </a>
          <FeeBadge status={payout.status} />
        </div>
      </div>
      {error && <Alert>{error}</Alert>}
      {open && (
        <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto]">
          <Input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={100}
            placeholder="Bank transfer reference (UTR), or a reason to cancel"
            aria-label="Transfer reference or reason"
          />
          <Button
            disabled={busy}
            onClick={() =>
              text.trim().length < 3
                ? setError("Enter the bank transfer reference first.")
                : run(`/admin/finance/payouts/${payout.id}/mark-paid`, { reference: text.trim() })
            }
          >
            Mark paid
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() =>
              text.trim().length < 3
                ? setError("Enter a reason for cancelling.")
                : window.confirm("Cancel this payout? Its payments go back into the next payout.") &&
                  run(`/admin/finance/payouts/${payout.id}/cancel`, { reason: text.trim() })
            }
          >
            Cancel payout
          </Button>
        </div>
      )}
    </div>
  );
}
