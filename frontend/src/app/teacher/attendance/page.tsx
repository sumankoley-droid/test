import type { Metadata } from "next";

import { ClassAttendanceTable, StudentAttendanceTable } from "@/components/attendance/report-tables";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { ClassAttendanceRow, StudentAttendanceRow } from "@/types/attendance";

export const metadata: Metadata = { title: "Attendance" };

const TABS = [
  { value: "students", label: "By student" },
  { value: "below", label: "Below minimum" },
  { value: "classes", label: "By class" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherAttendancePage({ searchParams }: Props) {
  const raw = await searchParams;
  const tab = TABS.some((t) => t.value === raw.tab) ? String(raw.tab) : "students";
  const page = Math.max(1, Number(raw.page) || 1);
  const exportKind = tab === "classes" ? "classes" : "students";

  return (
    <>
      <PageHeader
        title="Attendance"
        description="Attendance in your completed classes. Approved leave counts as excused, not absent."
        actions={
          <a href={`/api/v1/attendance/teacher/export?kind=${exportKind}`} className={buttonClass("secondary")}>
            Download Excel
          </a>
        }
      />
      <LinkTabs basePath="/teacher/attendance" current={tab} options={TABS} param="tab" />
      {tab === "classes" ? <ClassesTab page={page} /> : <StudentsTab belowOnly={tab === "below"} />}
    </>
  );
}

async function StudentsTab({ belowOnly }: { belowOnly: boolean }) {
  const rows = await serverApi<StudentAttendanceRow[]>("/attendance/teacher/students");
  return <StudentAttendanceTable rows={belowOnly ? rows.filter((r) => r.below_minimum) : rows} />;
}

async function ClassesTab({ page }: { page: number }) {
  const rows = await serverApi<Page<ClassAttendanceRow>>(`/attendance/teacher/classes?page=${page}&page_size=20`);
  return (
    <>
      <ClassAttendanceTable rows={rows.items} linkBase="/teacher/classes" />
      <Pagination page={page} pageSize={20} total={rows.total} basePath="/teacher/attendance" params={{ tab: "classes" }} />
    </>
  );
}
