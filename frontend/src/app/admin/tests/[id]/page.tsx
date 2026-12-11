import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AnalysisView } from "@/components/exams/analysis-view";
import { ExamStatusBadge } from "@/components/exams/exam-status-badge";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { ExamAnalysis } from "@/types/exams";

export const metadata: Metadata = { title: "Test results" };

type Props = { params: Promise<{ id: string }> };

export default async function AdminTestResultsPage({ params }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let analysis: ExamAnalysis;
  try {
    analysis = await serverApi<ExamAnalysis>(`/admin/exams/${id}/analysis`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  const exam = analysis.exam;
  return (
    <>
      <PageHeader
        title={exam.title}
        description={`${exam.subject} · ${exam.question_count} questions`}
        actions={
          <div className="flex items-center gap-3">
            <ExamStatusBadge status={exam.status} removed={exam.removed} />
            <Link href="/admin/tests" className={buttonClass("secondary")}>
              All tests
            </Link>
          </div>
        }
      />
      {exam.removed && <Alert>Removed: {exam.removed_reason}</Alert>}
      <AnalysisView analysis={analysis} exportUrl={`/api/v1/admin/exams/${exam.id}/analysis.xlsx`} />
    </>
  );
}
