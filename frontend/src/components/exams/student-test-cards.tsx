import Link from "next/link";

import { Card, EmptyState } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";
import { formatMarks, type StudentExamCard } from "@/types/exams";

import { ExamStatusBadge } from "./exam-status-badge";

export function StudentTestCards({ tests, empty }: { tests: StudentExamCard[]; empty: string }) {
  if (tests.length === 0) return <EmptyState title={empty} />;
  return (
    <ul className="grid gap-4 sm:grid-cols-2">
      {tests.map((test) => (
        <li key={test.id}>
          <Card className="space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-semibold">{test.title}</h3>
                <p className="text-sm text-slate-600">
                  {test.subject}
                  {test.chapter ? ` · ${test.chapter}` : ""} · {test.teacher_name}
                </p>
              </div>
              <ExamStatusBadge status={test.status} />
            </div>
            <dl className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Opens</dt>
                <dd>{formatDateTime(test.starts_at)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Closes</dt>
                <dd>{formatDateTime(test.ends_at)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Duration</dt>
                <dd>{formatDuration(test.duration_minutes)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Marks</dt>
                <dd>
                  {formatMarks(test.total_marks)} ({test.question_count} questions)
                </dd>
              </div>
            </dl>
            {test.result_visible && test.best_score !== null && (
              <p className="text-sm">
                Best score: <span className="font-medium">{formatMarks(test.best_score)}</span> ({test.best_percentage}%) ·{" "}
                {test.passed ? <span className="text-emerald-700">Passed</span> : <span className="text-red-700">Not passed</span>}
              </p>
            )}
            <div className="flex flex-wrap gap-3 text-sm">
              <Link href={`/student/tests/${test.id}`} className="font-medium text-brand-700 hover:underline">
                {test.in_progress_attempt_id ? "Resume" : "Open"}
              </Link>
              {test.latest_attempt_id && !test.in_progress_attempt_id && (
                <Link href={`/student/tests/${test.id}/result`} className="text-brand-700 hover:underline">
                  Result
                </Link>
              )}
              <span className="text-slate-500">
                Attempts {test.attempts_used} of {test.max_attempts}
              </span>
            </div>
          </Card>
        </li>
      ))}
    </ul>
  );
}
