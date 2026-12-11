import type { Metadata } from "next";

import { AdminTestTable } from "@/components/exams/admin-test-table";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { AdminExamRow } from "@/types/exams";

export const metadata: Metadata = { title: "Tests and results" };

const TABS = [
  { value: "all", label: "All" },
  { value: "scheduled", label: "Scheduled" },
  { value: "live", label: "Live" },
  { value: "closed", label: "Closed" },
  { value: "results_published", label: "Results published" },
  { value: "removed", label: "Removed" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminTestsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = TABS.some((t) => t.value === raw.status) ? String(raw.status) : "all";
  const q = typeof raw.q === "string" ? raw.q.trim() : "";
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ page: String(page), page_size: "25" });
  if (status === "removed") query.set("removed", "true");
  else if (status !== "all") query.set("status", status);
  if (q) query.set("q", q);
  const tests = await serverApi<Page<AdminExamRow>>(`/admin/exams?${query}`);
  const keep: Record<string, string> = q ? { q } : {};

  return (
    <>
      <PageHeader title="Tests and results" description="Every test on the platform. Remove any that are inappropriate." />
      <form action="/admin/tests" className="flex max-w-md gap-2">
        <input type="hidden" name="status" value={status} />
        <Input name="q" placeholder="Search title, subject or teacher" defaultValue={q} aria-label="Search tests" />
        <button type="submit" className={buttonClass("secondary")}>
          Search
        </button>
      </form>
      <LinkTabs basePath="/admin/tests" current={status} options={TABS} keep={keep} />
      <AdminTestTable tests={tests.items} />
      <Pagination page={page} pageSize={25} total={tests.total} basePath="/admin/tests" params={{ status, ...keep }} />
    </>
  );
}
