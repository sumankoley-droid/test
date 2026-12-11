const TONES: Record<string, string> = {
  due: "bg-amber-50 text-amber-800 ring-amber-200",
  overdue: "bg-red-50 text-red-800 ring-red-200",
  paid: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  created: "bg-slate-100 text-slate-700 ring-slate-200",
  failed: "bg-red-50 text-red-800 ring-red-200",
  refunded: "bg-slate-100 text-slate-700 ring-slate-200",
  partially_refunded: "bg-amber-50 text-amber-800 ring-amber-200",
  requested: "bg-amber-50 text-amber-800 ring-amber-200",
  approved: "bg-blue-50 text-blue-800 ring-blue-200",
  rejected: "bg-red-50 text-red-800 ring-red-200",
  processed: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  pending: "bg-amber-50 text-amber-800 ring-amber-200",
  processing: "bg-blue-50 text-blue-800 ring-blue-200",
  verified: "bg-emerald-50 text-emerald-800 ring-emerald-200",
};

/** Status badge for fees, payments, refunds, payouts and bank details. */
export function FeeBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${
        TONES[status] ?? TONES.created
      }`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
