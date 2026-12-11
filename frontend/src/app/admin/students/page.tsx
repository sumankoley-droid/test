import type { Metadata } from "next";

import { StudentTable } from "@/components/admin/student-table";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page, User } from "@/types/api";

export const metadata: Metadata = { title: "Students" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminStudentsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const q = typeof raw.q === "string" ? raw.q.trim() : "";
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ page: String(page), page_size: "25", ...(q ? { q } : {}) });
  const students = await serverApi<Page<User>>(`/admin/students?${query}`);

  return (
    <>
      <PageHeader title="Students" description="Blocked students cannot log in or take any action." />
      <form action="/admin/students" className="flex max-w-md gap-2">
        <Input name="q" placeholder="Search name or email" defaultValue={q} aria-label="Search students" />
        <button type="submit" className={buttonClass("secondary")}>
          Search
        </button>
      </form>
      <StudentTable students={students.items} />
      <Pagination page={page} pageSize={25} total={students.total} basePath="/admin/students" params={q ? { q } : {}} />
    </>
  );
}
