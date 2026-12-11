import type { ReactNode } from "react";

import { Alert } from "@/components/ui/alert";
import { Card, StatCard } from "@/components/ui/card";
import { formatDateTime } from "@/lib/format";
import { formatMarks, type AttemptResult, type ReviewItem, type ReviewOutcome } from "@/types/exams";

const OUTCOME: Record<ReviewOutcome, { label: string; tone: string }> = {
  correct: { label: "Correct", tone: "bg-emerald-50 text-emerald-800 ring-emerald-200" },
  wrong: { label: "Wrong", tone: "bg-red-50 text-red-800 ring-red-200" },
  unanswered: { label: "Not answered", tone: "bg-slate-100 text-slate-700 ring-slate-200" },
  pending: { label: "Awaiting marks", tone: "bg-amber-50 text-amber-800 ring-amber-200" },
};

const REASON: Record<string, string> = {
  manual: "Submitted",
  time_up: "Submitted automatically when time ran out",
  tab_switches: "Submitted automatically after repeated tab switches",
  removed: "Closed when the test was removed",
};

function minutes(seconds: number | null): string {
  if (seconds === null) return "—";
  const m = Math.floor(seconds / 60);
  return `${m} min ${seconds % 60} s`;
}

/** Score, percentage, pass/fail, counts, time, rank and the question-wise review (6.3). */
export function ResultView({ result, fileLinks = false }: { result: AttemptResult; fileLinks?: boolean }) {
  return (
    <div className="space-y-6">
      {result.message && <Alert tone="info">{result.message}</Alert>}
      {result.score !== null && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard label="Score" value={`${formatMarks(result.score)} / ${formatMarks(result.total_marks)}`} />
          <StatCard label="Percentage" value={result.percentage === null ? "—" : `${result.percentage}%`} />
          <StatCard
            label="Result"
            value={
              result.passed ? <span className="text-emerald-700">Pass</span> : <span className="text-red-700">Fail</span>
            }
          />
          <StatCard label="Rank" value={result.rank ? `${result.rank} of ${result.ranked_students}` : "—"} />
        </div>
      )}
      <Card className="grid gap-3 text-sm sm:grid-cols-4">
        <Fact label="Correct / wrong / unanswered">
          {result.correct_count === null ? "—" : `${result.correct_count} / ${result.wrong_count} / ${result.unanswered_count}`}
        </Fact>
        <Fact label="Time taken">{minutes(result.time_taken_seconds)}</Fact>
        <Fact label="Submitted">{formatDateTime(result.submitted_at)}</Fact>
        <Fact label="How">{result.submit_reason ? REASON[result.submit_reason] : "In progress"}</Fact>
      </Card>

      {result.review.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">Question-wise review</h2>
          {!result.show_correct_answers && (
            <p className="text-sm text-slate-600">Your teacher has chosen not to show the correct answers.</p>
          )}
          <ol className="space-y-3">
            {result.review.map((item) => (
              <li key={item.question_id}>
                <ReviewCard item={item} fileLinks={fileLinks} />
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p>{children}</p>
    </div>
  );
}

function ReviewCard({ item, fileLinks }: { item: ReviewItem; fileLinks: boolean }) {
  const outcome = OUTCOME[item.outcome];
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium">Question {item.number}</h3>
        <div className="flex items-center gap-2 text-sm">
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${outcome.tone}`}>
            {outcome.label}
          </span>
          <span className="text-slate-600">
            {formatMarks(item.marks_awarded)} / {formatMarks(item.marks)}
          </span>
        </div>
      </div>
      <p className="whitespace-pre-line">{item.text}</p>
      {item.has_image && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={`/api/v1/questions/${item.question_id}/image`} alt="Figure for this question" className="max-h-60 rounded border border-slate-200" />
      )}
      {item.options.length > 0 && (
        <ul className="space-y-1 text-sm">
          {item.options.map((option) => (
            <li
              key={option.id}
              className={`rounded-md px-3 py-1.5 ${
                option.is_correct ? "bg-emerald-50 text-emerald-900" : option.selected ? "bg-red-50 text-red-900" : ""
              }`}
            >
              {option.selected ? "● " : "○ "}
              {option.text}
              {option.is_correct && <span className="ml-2 text-xs font-medium">(correct)</span>}
              {option.selected && <span className="ml-2 text-xs">(your answer)</span>}
            </li>
          ))}
        </ul>
      )}
      {item.text_answer && (
        <p className="whitespace-pre-line border-l-4 border-slate-200 pl-3 text-sm">
          <span className="block text-xs text-slate-500">Answer</span>
          {item.text_answer}
        </p>
      )}
      {item.file_name &&
        (fileLinks && item.answer_id ? (
          <a href={`/api/v1/exams/answers/${item.answer_id}/file`} target="_blank" rel="noreferrer" className="text-sm text-brand-700 underline">
            Open {item.file_name}
          </a>
        ) : (
          <p className="text-sm">File: {item.file_name}</p>
        ))}
      {item.accepted_answers && (
        <p className="text-sm text-emerald-800">Accepted answers: {item.accepted_answers.join(", ")}</p>
      )}
      {item.explanation && <p className="text-sm text-slate-700">Explanation: {item.explanation}</p>}
      {item.teacher_comment && <p className="text-sm text-slate-700">Teacher&apos;s comment: {item.teacher_comment}</p>}
    </Card>
  );
}
