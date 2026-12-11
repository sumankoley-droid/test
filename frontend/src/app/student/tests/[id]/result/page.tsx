import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { ResultView } from "@/components/exams/result-view";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { loadOverview } from "@/components/exams/load";
import { serverApi } from "@/lib/api/server";
import type { AttemptResult } from "@/types/exams";

export const metadata: Metadata = { title: "Test result" };

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function TestResultPage({ params, searchParams }: Props) {
  const [{ id }, raw] = await Promise.all([params, searchParams]);
  const test = await loadOverview(id);
  if (!test) notFound();
  const requested = typeof raw.attempt === "string" && /^\d+$/.test(raw.attempt) ? Number(raw.attempt) : null;
  const attemptId = requested ?? test.latest_attempt_id;
  if (attemptId === null) redirect(`/student/tests/${test.id}`);
  const result = await serverApi<AttemptResult>(`/exams/attempts/${attemptId}/result`);

  return (
    <>
      <PageHeader
        title={`Result: ${result.exam_title}`}
        description={`${result.subject} · attempt ${result.attempt_number}`}
        actions={
          <div className="flex gap-2">
            {result.result_visible && (
              <a href={`/api/v1/exams/attempts/${result.attempt_id}/result-card.pdf`} className={buttonClass("secondary")}>
                Download result card
              </a>
            )}
            <Link href="/student/tests?tab=completed" className={buttonClass("secondary")}>
              My tests
            </Link>
          </div>
        }
      />
      {result.attempts.length > 1 && (
        <nav className="flex flex-wrap gap-2 text-sm">
          {result.attempts.map((a) => (
            <Link
              key={a.attempt_id}
              href={`/student/tests/${test.id}/result?attempt=${a.attempt_id}`}
              className={buttonClass(a.attempt_id === result.attempt_id ? "primary" : "secondary")}
            >
              Attempt {a.attempt_number}
            </Link>
          ))}
        </nav>
      )}
      <ResultView result={result} fileLinks />
    </>
  );
}
