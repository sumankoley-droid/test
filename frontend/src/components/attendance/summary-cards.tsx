import { StatCard } from "@/components/ui/card";
import type { AttendanceSummary } from "@/types/attendance";

export function percentText(summary: AttendanceSummary): string {
  return summary.percent === null ? "—" : `${summary.percent}%`;
}

export function SummaryCards({ summary, minimum }: { summary: AttendanceSummary; minimum?: number }) {
  const below = minimum !== undefined && summary.percent !== null && summary.percent < minimum;
  return (
    <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-5">
      <StatCard
        label={minimum !== undefined ? `Attendance (minimum ${minimum}%)` : "Attendance"}
        value={<span className={below ? "text-red-700" : undefined}>{percentText(summary)}</span>}
      />
      <StatCard label="Present" value={summary.present} />
      <StatCard label="Late" value={summary.late} />
      <StatCard label="Absent" value={summary.absent} />
      <StatCard label="Excused" value={summary.excused} />
    </div>
  );
}
