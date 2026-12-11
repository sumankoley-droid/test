import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AnalysisView } from "@/components/exams/analysis-view";
import { PublishResultsButton } from "@/components/exams/exam-files-and-actions";
import { ExamStatusBadge } from "@/components/exams/exam-status-badge";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { formatDateTime } from "@/lib/format";
import type { ExamAnalysis, ExamDetail } from "@/types/exams";

export const metadata: Metadata = { title: "Results and analysis" };

type Props = { params: Promise<{ id: string }> };

export default async function TestResultsPage({ params }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let exam: ExamDetail;
  let analysis: ExamAnalysis;
  try {
    [exam, analysis] = await Promise.all([
      serverApi<ExamDetail>(`/exams/${id}`),
      serverApi<ExamAnalysis>(`/exams/${id}/analysis`),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  return (
    <>
      <PageHeader
        title={`Results: ${exam.title}`}
        actions={
          <div className="flex items-center gap-3">
            <ExamStatusBadge status={exam.status} removed={exam.removed} />
            <Link href={`/teacher/tests/${exam.id}`} className={buttonClass("secondary")}>
              Test settings
            </Link>
          </div>
        }
      />
      {exam.result_release === "on_publish" &&
        (exam.status === "results_published" ? (
          <Alert tone="success">Results published {formatDateTime(exam.results_published_at)}.</Alert>
        ) : exam.can_publish_results ? (
          <PublishResultsButton examId={exam.id} />
        ) : (
          <Alert tone="info">
            Students see their results after you publish them. You can publish once the test closes and every
            answer is marked.
          </Alert>
        ))}
      <AnalysisView
        analysis={analysis}
        exportUrl={`/api/v1/exams/${exam.id}/analysis.xlsx`}
        attemptHref={(attemptId) => `/teacher/tests/${exam.id}/attempts/${attemptId}`}
      />
    </>
  );
}
