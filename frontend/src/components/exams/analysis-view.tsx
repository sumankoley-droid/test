import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { Card, StatCard } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";
import { QUESTION_TYPE_LABEL, formatMarks, type ExamAnalysis, type StudentProgressStatus } from "@/types/exams";

const STATUS_TEXT: Record<StudentProgressStatus, string> = {
  evaluated: "Marked",
  awaiting_evaluation: "Awaiting marks",
  in_progress: "In progress",
  not_attempted: "Not attempted",
};

/** Teacher and admin analysis (6.3): summary, student-wise results, question difficulty. */
export function AnalysisView({
  analysis,
  exportUrl,
  attemptHref,
}: {
  analysis: ExamAnalysis;
  exportUrl: string;
  attemptHref?: (attemptId: number) => string;
}) {
  const { summary, exam } = analysis;
  const students = [...analysis.students].sort(
    (a, b) => (a.rank ?? Number.MAX_SAFE_INTEGER) - (b.rank ?? Number.MAX_SAFE_INTEGER) || a.name.localeCompare(b.name),
  );
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Attempted" value={`${summary.attempted} of ${summary.assigned}`} />
        <StatCard
          label="Average"
          value={summary.average_score ? `${formatMarks(summary.average_score)} / ${formatMarks(exam.total_marks)}` : "—"}
        />
        <StatCard
          label="Highest / lowest"
          value={summary.highest_score ? `${formatMarks(summary.highest_score)} / ${formatMarks(summary.lowest_score)}` : "—"}
        />
        <StatCard label="Pass rate" value={summary.pass_percentage === null ? "—" : `${summary.pass_percentage}%`} />
      </div>
      {summary.awaiting_evaluation > 0 && (
        <p className="text-sm text-amber-800">
          {summary.awaiting_evaluation} student{summary.awaiting_evaluation === 1 ? "" : "s"} waiting for marks.
        </p>
      )}

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Students</h2>
          <a href={exportUrl} className={buttonClass("secondary")}>
            Export to Excel
          </a>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
              <tr>
                <th className="px-3 py-2">Rank</th>
                <th className="px-3 py-2">Student</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Score</th>
                <th className="px-3 py-2">Result</th>
                <th className="px-3 py-2">Time</th>
                <th className="px-3 py-2">Submitted</th>
                <th className="px-3 py-2">Tab switches</th>
                {attemptHref && <th className="px-3 py-2" />}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {students.map((row) => (
                <tr key={row.student_id}>
                  <td className="px-3 py-2">{row.rank ?? "—"}</td>
                  <td className="px-3 py-2">
                    <p className="font-medium">{row.name}</p>
                    <p className="text-xs text-slate-500">{row.email}</p>
                  </td>
                  <td className="px-3 py-2">{STATUS_TEXT[row.status]}</td>
                  <td className="px-3 py-2">
                    {row.score === null ? "—" : `${formatMarks(row.score)} (${row.percentage}%)`}
                  </td>
                  <td className="px-3 py-2">
                    {row.passed === null ? "—" : row.passed ? <span className="text-emerald-700">Pass</span> : <span className="text-red-700">Fail</span>}
                  </td>
                  <td className="px-3 py-2">{row.time_taken_seconds ? formatDuration(Math.ceil(row.time_taken_seconds / 60)) : "—"}</td>
                  <td className="px-3 py-2">{formatDateTime(row.submitted_at)}</td>
                  <td className="px-3 py-2">{row.tab_switch_count ?? "—"}</td>
                  {attemptHref && (
                    <td className="px-3 py-2 text-right">
                      {row.attempt_id && (
                        <Link href={attemptHref(row.attempt_id)} className="text-brand-700 hover:underline">
                          Answers
                        </Link>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Question difficulty</h2>
        <p className="text-sm text-slate-600">Share of marked students who answered each question wrong.</p>
        <ul className="space-y-3">
          {analysis.questions.map((question) => (
            <li key={question.question_id} className="space-y-1 text-sm">
              <div className="flex justify-between gap-4">
                <span className="min-w-0 truncate">
                  {question.number}. {question.text}
                </span>
                <span className="shrink-0 text-slate-600">
                  {question.percent_wrong === null ? "—" : `${question.percent_wrong}% wrong`}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden>
                <div className="h-full bg-red-400" style={{ width: `${question.percent_wrong ?? 0}%` }} />
              </div>
              <p className="text-xs text-slate-500">
                {QUESTION_TYPE_LABEL[question.type]} · {question.correct} correct · {question.wrong} wrong ·{" "}
                {question.unanswered} unanswered{question.pending ? ` · ${question.pending} awaiting marks` : ""}
              </p>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
