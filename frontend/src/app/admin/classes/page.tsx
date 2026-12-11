import type { Metadata } from "next";

import { ClassList } from "@/components/classes/class-list";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { ClassSummary } from "@/types/classes";

export const metadata: Metadata = { title: "All classes" };

const STATUSES = [
  { value: "all", label: "All" },
  { value: "scheduled", label: "Scheduled" },
  { value: "live", label: "Live" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminClassesPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "all";
  const q = typeof raw.q === "string" ? raw.q.trim() : "";
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ page: String(page), page_size: "20" });
  if (status !== "all") query.set("status", status);
  if (q) query.set("q", q);
  const classes = await serverApi<Page<ClassSummary>>(`/admin/classes?${query}`);
  const keep: Record<string, string> = q ? { status, q } : { status };

  return (
    <>
      <PageHeader title="All classes" description={`${classes.total} classes`} />
      <form action="/admin/classes" className="flex max-w-md gap-2">
        <input type="hidden" name="status" value={status} />
        <Input name="q" placeholder="Search title or subject" defaultValue={q} aria-label="Search classes" />
        <button type="submit" className={buttonClass("secondary")}>
          Search
        </button>
      </form>
      <LinkTabs basePath="/admin/classes" current={status} options={STATUSES} keep={q ? { q } : {}} />
      <ClassList classes={classes.items} viewer="admin" linkBase="/admin/classes" />
      <Pagination page={page} pageSize={20} total={classes.total} basePath="/admin/classes" params={keep} />
    </>
  );
}
