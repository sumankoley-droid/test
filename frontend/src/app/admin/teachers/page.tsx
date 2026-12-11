import type { Metadata } from "next";

import { TeacherReviewList } from "@/components/admin/teacher-review-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page, TeacherAdminView } from "@/types/api";

import { LinkTabs } from "@/components/ui/tabs";

export const metadata: Metadata = { title: "Teachers" };

const STATUSES = [
  { value: "pending", label: "Pending verification" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "suspended", label: "Suspended" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminTeachersPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "pending";
  const page = Math.max(1, Number(raw.page) || 1);
  const teachers = await serverApi<Page<TeacherAdminView>>(
    `/admin/teachers?status=${status}&page=${page}&page_size=20`,
  );

  return (
    <>
      <PageHeader title="Teachers" description="Check details and documents before a profile goes live." />
      <LinkTabs basePath="/admin/teachers" current={status} options={STATUSES} />
      <TeacherReviewList teachers={teachers.items} />
      <Pagination page={page} pageSize={20} total={teachers.total} basePath="/admin/teachers" params={{ status }} />
    </>
  );
}
