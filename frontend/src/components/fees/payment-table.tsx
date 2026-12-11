import { EmptyState } from "@/components/ui/card";
import { formatDateTime, formatINR } from "@/lib/format";
import type { Payment } from "@/types/payments";

import { FeeBadge } from "./fee-badge";
import { channelLabel, invoiceUrl, receiptUrl } from "./labels";

/** Payment history with receipt and invoice downloads. `viewer` decides the name column. */
export function PaymentTable({ payments, viewer }: { payments: Payment[]; viewer: "student" | "teacher" }) {
  if (payments.length === 0) return <EmptyState title="No payments yet" />;
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
          <tr>
            <th className="px-4 py-3">Date</th>
            <th className="px-4 py-3">For</th>
            <th className="px-4 py-3">{viewer === "student" ? "Teacher" : "Student"}</th>
            <th className="px-4 py-3 text-right">Amount</th>
            <th className="px-4 py-3">Paid by</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Documents</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {payments.map((payment) => (
            <tr key={payment.id} className="align-top">
              <td className="whitespace-nowrap px-4 py-3">{formatDateTime(payment.paid_at ?? payment.created_at)}</td>
              <td className="px-4 py-3">
                {payment.description ?? "Fee"}
                {payment.failure_reason && <p className="text-xs text-red-700">{payment.failure_reason}</p>}
                {payment.note && <p className="text-xs text-slate-500">{payment.note}</p>}
              </td>
              <td className="px-4 py-3">{viewer === "student" ? payment.teacher_name : payment.student_name}</td>
              <td className="whitespace-nowrap px-4 py-3 text-right">
                {formatINR(payment.amount)}
                {Number(payment.refunded_amount) > 0 && (
                  <p className="text-xs text-slate-500">refunded {formatINR(payment.refunded_amount)}</p>
                )}
                {viewer === "teacher" && Number(payment.commission_amount) > 0 && (
                  <p className="text-xs text-slate-500">commission {formatINR(payment.commission_amount)}</p>
                )}
              </td>
              <td className="px-4 py-3">{channelLabel(payment)}</td>
              <td className="px-4 py-3">
                <FeeBadge status={payment.status} />
              </td>
              <td className="space-x-3 whitespace-nowrap px-4 py-3">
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
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
