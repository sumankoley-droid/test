import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ResultView } from "@/components/exams/result-view";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { AttemptResult } from "@/types/exams";

export const metadata: Metadata = { title: "Student answers" };

type Props = { params: Promise<{ id: string; attemptId: string }> };

export default async function AttemptReviewPage({ params }: Props) {
  const { id, attemptId } = await params;
  if (!/^\d+$/.test(attemptId)) notFound();
  let result: AttemptResult;
  try {
    result = await serverApi<AttemptResult>(`/exams/attempts/${attemptId}/review`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  const pending = result.review.some((item) => item.outcome === "pending");

  return (
    <>
      <PageHeader
        title={`${result.student_name}: ${result.exam_title}`}
        description={`Attempt ${result.attempt_number}`}
        actions={
          <div className="flex gap-2">
            {pending && (
              <Link href="/teacher/evaluations" className={buttonClass("primary")}>
                Mark answers
              </Link>
            )}
            {result.score !== null && result.status === "evaluated" && (
              <a href={`/api/v1/exams/attempts/${result.attempt_id}/result-card.pdf`} className={buttonClass("secondary")}>
                Result card (PDF)
              </a>
            )}
            <Link href={`/teacher/tests/${id}/results`} className={buttonClass("secondary")}>
              Back to results
            </Link>
          </div>
        }
      />
      <ResultView result={result} fileLinks />
    </>
  );
}
