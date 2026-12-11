import { EXAM_STATUS_LABEL, type ExamStatus } from "@/types/exams";

const TONES: Record<ExamStatus, string> = {
  draft: "bg-slate-100 text-slate-700 ring-slate-200",
  scheduled: "bg-amber-50 text-amber-800 ring-amber-200",
  live: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  closed: "bg-blue-50 text-blue-800 ring-blue-200",
  results_published: "bg-violet-50 text-violet-800 ring-violet-200",
};

export function ExamStatusBadge({ status, removed = false }: { status: ExamStatus; removed?: boolean }) {
  if (removed) {
    return (
      <span className="inline-flex items-center rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-800 ring-1 ring-inset ring-red-200">
        Removed
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[status]}`}
    >
      {EXAM_STATUS_LABEL[status]}
    </span>
  );
}
