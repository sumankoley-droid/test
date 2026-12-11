import { Card, EmptyState } from "@/components/ui/card";
import { formatDay, formatINR } from "@/lib/format";
import type { FeeDue, PaymentConfig } from "@/types/payments";

import { FeeBadge } from "./fee-badge";
import { PLAN_LABEL, receiptUrl } from "./labels";
import { PayButton } from "./pay-button";

/** A student's fees: open ones first, each with Pay Now; paid ones with their receipt. */
export function StudentDueList({ dues, config }: { dues: FeeDue[]; config: PaymentConfig }) {
  if (dues.length === 0) {
    return <EmptyState title="No fees yet">Fees appear here once a teacher accepts your booking.</EmptyState>;
  }
  return (
    <ul className="space-y-4">
      {dues.map((due) => (
        <li key={due.id}>
          <Card className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="font-semibold">{due.description}</h3>
                <p className="text-sm text-slate-600">
                  {due.teacher_name} · {PLAN_LABEL[due.fee_plan]} fee · {due.period_label}
                </p>
              </div>
              <FeeBadge status={due.status} />
            </div>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-xs text-slate-500">Fee</dt>
                <dd>{formatINR(due.amount)}</dd>
              </div>
              {Number(due.late_fee) > 0 && (
                <div>
                  <dt className="text-xs text-slate-500">Late fee</dt>
                  <dd>{formatINR(due.late_fee)}</dd>
                </div>
              )}
              <div>
                <dt className="text-xs text-slate-500">Total</dt>
                <dd className="font-semibold">{formatINR(due.total)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">{due.status === "paid" ? "Was due" : "Due by"}</dt>
                <dd className={due.status === "overdue" ? "font-medium text-red-700" : undefined}>
                  {formatDay(due.due_date)}
                </dd>
              </div>
            </dl>
            {due.status === "paid" ? (
              due.payment_id && (
                <a href={receiptUrl(due.payment_id)} target="_blank" rel="noreferrer" className="text-sm font-medium text-brand-700 underline">
                  Download receipt
                </a>
              )
            ) : (
              <PayButton due={due} config={config} />
            )}
          </Card>
        </li>
      ))}
    </ul>
  );
}
