import type { Metadata } from "next";
import Link from "next/link";

import { ExamStatusBadge } from "@/components/exams/exam-status-badge";
import { buttonClass } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import { formatDateTime } from "@/lib/format";
import type { Page } from "@/types/api";
import { formatMarks, type ExamSummary } from "@/types/exams";

export const metadata: Metadata = { title: "Tests" };

const TABS = [
  { value: "all", label: "All" },
  { value: "draft", label: "Drafts" },
  { value: "scheduled", label: "Scheduled" },
  { value: "live", label: "Live" },
  { value: "closed", label: "Closed" },
  { value: "results_published", label: "Results published" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherTestsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = TABS.some((t) => t.value === raw.status) ? String(raw.status) : "all";
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ page: String(page), page_size: "20", ...(status === "all" ? {} : { status }) });
  const tests = await serverApi<Page<ExamSummary>>(`/exams?${query}`);

  return (
    <>
      <PageHeader
        title="Tests"
        description="Create tests from your question bank, assign them, and review results."
        actions={
          <div className="flex gap-2">
            <Link href="/teacher/question-bank" className={buttonClass("secondary")}>
              Question bank
            </Link>
            <Link href="/teacher/tests/new" className={buttonClass("primary")}>
              New test
            </Link>
          </div>
        }
      />
      <LinkTabs basePath="/teacher/tests" current={status} options={TABS} />
      {tests.items.length === 0 ? (
        <EmptyState title="No tests here yet" />
      ) : (
        <ul className="space-y-3">
          {tests.items.map((test) => (
            <li key={test.id}>
              <Link
                href={`/teacher/tests/${test.id}`}
                className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-brand-600"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold">{test.title}</p>
                    <p className="text-sm text-slate-600">
                      {test.subject}
                      {test.chapter ? ` · ${test.chapter}` : ""} · {test.question_count} questions ·{" "}
                      {formatMarks(test.total_marks)} marks
                    </p>
                  </div>
                  <ExamStatusBadge status={test.status} removed={test.removed} />
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {formatDateTime(test.starts_at)} to {formatDateTime(test.ends_at)} · assigned to {test.assigned_count} ·{" "}
                  {test.attempt_count} attempts
                  {test.pending_evaluation > 0 && (
                    <span className="font-medium text-amber-700"> · {test.pending_evaluation} need marks</span>
                  )}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Pagination page={page} pageSize={20} total={tests.total} basePath="/teacher/tests" params={{ status }} />
    </>
  );
}
