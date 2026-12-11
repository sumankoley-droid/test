import type { Metadata } from "next";

import { StudentAttendanceTable, TeacherAttendanceTable } from "@/components/attendance/report-tables";
import { SummaryCards } from "@/components/attendance/summary-cards";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { AdminAttendanceOverview } from "@/types/attendance";

export const metadata: Metadata = { title: "Attendance overview" };

export default async function AdminAttendancePage() {
  const overview = await serverApi<AdminAttendanceOverview>("/admin/attendance/overview");
  const below = overview.students.filter((s) => s.below_minimum).length;
  return (
    <>
      <PageHeader
        title="Attendance overview"
        description={`Completed classes across the platform. ${below} students are below the ${overview.minimum_percent}% minimum.`}
        actions={
          <div className="flex gap-2">
            <a href="/api/v1/admin/attendance/export?kind=teachers" className={buttonClass("secondary")}>
              Excel by teacher
            </a>
            <a href="/api/v1/admin/attendance/export?kind=students" className={buttonClass("secondary")}>
              Excel by student
            </a>
          </div>
        }
      />
      <SummaryCards summary={overview.totals} minimum={overview.minimum_percent} />
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">By teacher</h2>
        <TeacherAttendanceTable rows={overview.teachers} />
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">By student (lowest first)</h2>
        <StudentAttendanceTable rows={overview.students} />
      </section>
    </>
  );
}
