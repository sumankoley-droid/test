import type { Metadata } from "next";

import { LeaveRequestList } from "@/components/attendance/leave-request-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { LeaveRequest } from "@/types/attendance";

export const metadata: Metadata = { title: "Leave requests" };

const STATUSES = [
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "all", label: "All" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherLeaveRequestsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "pending";
  const page = Math.max(1, Number(raw.page) || 1);
  const filter = status === "all" ? "" : `&status=${status}`;
  const requests = await serverApi<Page<LeaveRequest>>(`/leave-requests?page=${page}&page_size=20${filter}`);

  return (
    <>
      <PageHeader
        title="Leave requests"
        description="Approved leave marks the student Excused for those classes; it does not lower their attendance."
      />
      <LinkTabs basePath="/teacher/leave-requests" current={status} options={STATUSES} />
      <LeaveRequestList requests={requests.items} viewer="teacher" />
      <Pagination page={page} pageSize={20} total={requests.total} basePath="/teacher/leave-requests" params={{ status }} />
    </>
  );
}
