import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ExamAssign } from "@/components/exams/exam-assign";
import { DeleteTestButton, QuestionPaper } from "@/components/exams/exam-files-and-actions";
import { ExamQuestionsEditor } from "@/components/exams/exam-questions-editor";
import { ExamSettingsForm } from "@/components/exams/exam-settings-form";
import { ExamStatusBadge } from "@/components/exams/exam-status-badge";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { Card, PageHeader } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { formatDateTime, formatDuration } from "@/lib/format";
import type { Batch, TeacherStudent } from "@/types/api";
import { formatMarks, type AssignedStudent, type ExamDetail } from "@/types/exams";

export const metadata: Metadata = { title: "Test" };

type Props = { params: Promise<{ id: string }> };

async function loadExam(id: string): Promise<ExamDetail | null> {
  if (!/^\d+$/.test(id)) return null;
  try {
    return await serverApi<ExamDetail>(`/exams/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

function SettingsSummary({ exam }: { exam: ExamDetail }) {
  const rows: [string, string][] = [
    ["Window", `${formatDateTime(exam.starts_at)} to ${formatDateTime(exam.ends_at)}`],
    ["Duration", formatDuration(exam.duration_minutes)],
    ["Marks", `${formatMarks(exam.total_marks)} total, ${formatMarks(exam.pass_marks)} to pass`],
    ["Negative marking", exam.negative_marking ? `${formatMarks(exam.negative_marks_per_wrong)} per wrong answer` : "Off"],
    ["Results", exam.result_release === "instant" ? "Shown instantly" : "After you publish them"],
    ["Correct answers in review", exam.show_correct_answers ? "Shown" : "Hidden"],
    ["Attempts", String(exam.max_attempts)],
    ["Shuffle", [exam.shuffle_questions && "questions", exam.shuffle_options && "options"].filter(Boolean).join(" and ") || "Off"],
    ["Tab switches", exam.max_tab_switches === null ? "Not limited" : `Submitted after ${exam.max_tab_switches}`],
  ];
  return (
    <dl className="grid gap-3 text-sm sm:grid-cols-3">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs text-slate-500">{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
      {exam.instructions && (
        <div className="sm:col-span-3">
          <dt className="text-xs text-slate-500">Instructions</dt>
          <dd className="whitespace-pre-line">{exam.instructions}</dd>
        </div>
      )}
    </dl>
  );
}

export default async function TeacherTestPage({ params }: Props) {
  const { id } = await params;
  const exam = await loadExam(id);
  if (!exam) notFound();

  const assignable = !exam.removed && ["draft", "scheduled", "live"].includes(exam.status);
  const [students, batches, assigned] = await Promise.all([
    assignable ? serverApi<TeacherStudent[]>("/teachers/me/students") : Promise.resolve<TeacherStudent[]>([]),
    assignable ? serverApi<Batch[]>("/batches") : Promise.resolve<Batch[]>([]),
    serverApi<AssignedStudent[]>(`/exams/${exam.id}/students`),
  ]);

  return (
    <>
      <PageHeader
        title={exam.title}
        description={`${exam.subject}${exam.chapter ? ` · ${exam.chapter}` : ""} · ${exam.question_count} questions · ${formatMarks(exam.total_marks)} marks`}
        actions={
          <div className="flex items-center gap-3">
            <ExamStatusBadge status={exam.status} removed={exam.removed} />
            {exam.status !== "draft" && (
              <Link href={`/teacher/tests/${exam.id}/results`} className={buttonClass("secondary")}>
                Results and analysis
              </Link>
            )}
          </div>
        }
      />
      {exam.removed && <Alert>An admin removed this test: {exam.removed_reason}</Alert>}
      {exam.pending_evaluation > 0 && (
        <Alert tone="warning">
          {exam.pending_evaluation} attempt{exam.pending_evaluation === 1 ? "" : "s"} need your marks.{" "}
          <Link href="/teacher/evaluations" className="font-medium underline">
            Mark them now
          </Link>
        </Alert>
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Settings</h2>
        {exam.editable ? <ExamSettingsForm exam={exam} /> : <SettingsSummary exam={exam} />}
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Questions</h2>
        <ExamQuestionsEditor exam={exam} />
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Question paper (optional)</h2>
        <QuestionPaper exam={exam} />
      </Card>

      {assignable ? (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">{exam.status === "draft" ? "Publish and assign" : "Assign"}</h2>
          {exam.status === "draft" && (
            <p className="text-sm text-slate-600">
              Publishing locks nothing yet: you can still edit until the test opens. Students are notified now.
            </p>
          )}
          <ExamAssign exam={exam} students={students} batches={batches} assigned={assigned} />
        </Card>
      ) : (
        assigned.length > 0 && (
          <Card className="space-y-2">
            <h2 className="text-lg font-semibold">Assigned students</h2>
            <p className="text-sm text-slate-600">{assigned.map((s) => s.name).join(", ")}</p>
          </Card>
        )
      )}

      {exam.editable && exam.attempt_count === 0 && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">Delete</h2>
          <DeleteTestButton examId={exam.id} />
        </Card>
      )}
    </>
  );
}
