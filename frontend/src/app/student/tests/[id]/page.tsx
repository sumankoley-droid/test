import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ExamStatusBadge } from "@/components/exams/exam-status-badge";
import { loadOverview } from "@/components/exams/load";
import { StartTestButton } from "@/components/exams/start-test-button";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { Card, PageHeader } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";
import { formatMarks } from "@/types/exams";

export const metadata: Metadata = { title: "Test instructions" };

type Props = { params: Promise<{ id: string }> };

export default async function TestInstructionsPage({ params }: Props) {
  const { id } = await params;
  const test = await loadOverview(id);
  if (!test) notFound();

  const rules = [
    `Open from ${formatDateTime(test.starts_at)} to ${formatDateTime(test.ends_at)}.`,
    `You have ${formatDuration(test.duration_minutes)} once you start. The timer keeps running if you close the page.`,
    `${test.question_count} questions, ${formatMarks(test.total_marks)} marks. You need ${formatMarks(test.pass_marks)} to pass.`,
    test.negative_marking
      ? `Each wrong answer loses ${formatMarks(test.negative_marks_per_wrong)} marks. Unanswered questions score zero.`
      : "There is no negative marking.",
    test.max_attempts > 1 ? `You can attempt this test ${test.max_attempts} times.` : "You can attempt this test once.",
    "Answers save automatically. When time runs out, the test is submitted for you.",
    test.max_tab_switches !== null
      ? `Leaving the test page counts as a tab switch. After ${test.max_tab_switches}, the test is submitted automatically.`
      : "Leaving the test page is recorded.",
    test.result_release === "instant"
      ? "You see your result as soon as your answers are marked."
      : "Your teacher publishes the results after the test closes.",
  ];

  return (
    <>
      <PageHeader
        title={test.title}
        description={`${test.subject}${test.chapter ? ` · ${test.chapter}` : ""} · ${test.teacher_name}`}
        actions={<ExamStatusBadge status={test.status} />}
      />
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Before you start</h2>
        {test.instructions && <p className="whitespace-pre-line">{test.instructions}</p>}
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          {rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
        <p className="text-sm text-slate-600">
          Attempts used: {test.attempts_used} of {test.max_attempts}
        </p>
        {test.has_question_paper && test.status !== "scheduled" && (
          <a href={`/api/v1/exams/${test.id}/question-paper`} target="_blank" rel="noreferrer" className="text-sm text-brand-700 underline">
            Open the question paper (PDF)
          </a>
        )}
        {test.can_start ? (
          <StartTestButton examId={test.id} resume={test.in_progress_attempt_id !== null} />
        ) : (
          test.blocked_reason && <Alert tone="info">{test.blocked_reason}</Alert>
        )}
        {test.latest_attempt_id && !test.in_progress_attempt_id && (
          <Link href={`/student/tests/${test.id}/result`} className={buttonClass("secondary")}>
            View my result
          </Link>
        )}
      </Card>
    </>
  );
}
