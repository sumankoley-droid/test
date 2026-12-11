import { EmptyState } from "@/components/ui/card";
import { formatDateTime, formatDay, formatINR } from "@/lib/format";
import type { Payout } from "@/types/payments";

import { FeeBadge } from "./fee-badge";

export function statementUrl(payoutId: number): string {
  return `/api/v1/fees/payouts/${payoutId}/statement`;
}

/** Payouts with their statements. */
export function PayoutTable({ payouts, showTeacher = false }: { payouts: Payout[]; showTeacher?: boolean }) {
  if (payouts.length === 0) return <EmptyState title="No payouts yet" />;
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
          <tr>
            {showTeacher && <th className="px-4 py-3">Teacher</th>}
            <th className="px-4 py-3">Period</th>
            <th className="px-4 py-3 text-right">Collected</th>
            <th className="px-4 py-3 text-right">Commission</th>
            <th className="px-4 py-3 text-right">Received offline</th>
            <th className="px-4 py-3 text-right">Payout</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {payouts.map((payout) => (
            <tr key={payout.id}>
              {showTeacher && <td className="px-4 py-3 font-medium">{payout.teacher_name}</td>}
              <td className="whitespace-nowrap px-4 py-3">
                {formatDay(payout.period_start)} – {formatDay(payout.period_end)}
              </td>
              <td className="px-4 py-3 text-right">{formatINR(payout.gross_amount)}</td>
              <td className="px-4 py-3 text-right">{formatINR(payout.commission_amount)}</td>
              <td className="px-4 py-3 text-right">{formatINR(payout.offline_amount)}</td>
              <td className="px-4 py-3 text-right font-semibold">{formatINR(payout.net_amount)}</td>
              <td className="px-4 py-3">
                <FeeBadge status={payout.status} />
                {payout.paid_at && (
                  <p className="mt-1 text-xs text-slate-500">
                    {formatDateTime(payout.paid_at)}, ref {payout.payout_reference}
                  </p>
                )}
                {payout.status === "failed" && payout.note && <p className="mt-1 text-xs text-slate-500">{payout.note}</p>}
              </td>
              <td className="px-4 py-3">
                <a href={statementUrl(payout.id)} target="_blank" rel="noreferrer" className="text-brand-700 underline">
                  Statement
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
