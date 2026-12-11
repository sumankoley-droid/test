type Tone = "green" | "amber" | "red" | "blue" | "slate" | "violet";

const TONE_CLASSES: Record<Tone, string> = {
  green: "bg-emerald-50 text-emerald-800 ring-emerald-600/20 [&>i]:bg-emerald-500",
  amber: "bg-amber-50 text-amber-900 ring-amber-600/25 [&>i]:bg-amber-500",
  red: "bg-rose-50 text-rose-800 ring-rose-600/20 [&>i]:bg-rose-500",
  blue: "bg-brand-50 text-brand-700 ring-brand-600/20 [&>i]:bg-brand-500",
  slate: "bg-slate-100 text-slate-700 ring-slate-500/20 [&>i]:bg-slate-400",
  violet: "bg-violet-50 text-violet-800 ring-violet-600/20 [&>i]:bg-violet-500",
};

/** Which colour each status word means, across bookings, teachers, classes, tests and fees. */
const STATUS_TONE: Record<string, Tone> = {
  pending: "amber",
  due: "amber",
  scheduled: "blue",
  accepted: "blue",
  live: "violet",
  open: "blue",
  approved: "green",
  completed: "green",
  active: "green",
  paid: "green",
  valid: "green",
  present: "green",
  published: "green",
  results_published: "green",
  evaluated: "green",
  late: "amber",
  overdue: "red",
  rejected: "red",
  suspended: "red",
  blocked: "red",
  failed: "red",
  revoked: "red",
  absent: "red",
  cancelled: "slate",
  closed: "slate",
  draft: "slate",
  excused: "slate",
  refunded: "slate",
};

export function StatusBadge({ status }: { status: string }) {
  const tone = STATUS_TONE[status] ?? "slate";
  const label = status.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${TONE_CLASSES[tone]}`}
    >
      <i className="size-1.5 rounded-full" aria-hidden="true" />
      {label.charAt(0).toUpperCase() + label.slice(1)}
    </span>
  );
}
