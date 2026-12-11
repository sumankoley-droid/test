import type { Metadata } from "next";

import { AttendanceCalendar } from "@/components/attendance/attendance-calendar";
import { LeaveRequestForm } from "@/components/attendance/leave-request-form";
import { LeaveRequestList } from "@/components/attendance/leave-request-list";
import { SummaryCards, percentText } from "@/components/attendance/summary-cards";
import { monthLabel, parseMonth } from "@/components/classes/calendar-utils";
import { Alert } from "@/components/ui/alert";
import { Card, PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { Booking, Page } from "@/types/api";
import type { LeaveRequest, StudentReport } from "@/types/attendance";
import type { ClassSummary } from "@/types/classes";

export const metadata: Metadata = { title: "My attendance" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function StudentAttendancePage({ searchParams }: Props) {
  const month = parseMonth((await searchParams).month);
  const [report, leaves, upcoming, bookings] = await Promise.all([
    serverApi<StudentReport>(`/attendance/me?month=${month}`),
    serverApi<Page<LeaveRequest>>("/leave-requests?page_size=50"),
    serverApi<Page<ClassSummary>>("/classes?view=upcoming&page_size=50"),
    serverApi<Page<Booking>>("/bookings?status=accepted&page_size=100"),
  ]);
  const teachers = [...new Map(bookings.items.map((b) => [b.teacher_id, { id: b.teacher_id, name: b.teacher_name }])).values()];
  const below = report.overall.percent !== null && report.overall.percent < report.minimum_percent;

  return (
    <>
      <PageHeader title="My attendance" description="Approved leave counts as excused and does not lower your attendance." />
      {below && (
        <Alert tone="warning">
          Your attendance is {percentText(report.overall)}, below the required {report.minimum_percent}%.
        </Alert>
      )}
      <SummaryCards summary={report.overall} minimum={report.minimum_percent} />

      <Card>
        <AttendanceCalendar month={report.month} days={report.days} basePath="/student/attendance" />
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">By teacher</h2>
          {report.by_teacher.length === 0 ? (
            <p className="text-sm text-slate-600">No completed classes yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {report.by_teacher.map((row) => (
                <li key={row.teacher_id} className="flex justify-between gap-2 py-2">
                  <span>{row.teacher_name}</span>
                  <span className="font-medium">
                    {percentText(row.summary)} <span className="text-slate-500">({row.summary.held} classes)</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">By month</h2>
          {report.monthly.length === 0 ? (
            <p className="text-sm text-slate-600">No completed classes yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {report.monthly.map((row) => (
                <li key={row.month} className="flex justify-between gap-2 py-2">
                  <span>{monthLabel(row.month)}</span>
                  <span className="font-medium">
                    {percentText(row.summary)}{" "}
                    <span className="text-slate-500">
                      ({row.summary.present + row.summary.late} of {row.summary.held - row.summary.excused})
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Apply for leave</h2>
        <LeaveRequestForm classes={upcoming.items} teachers={teachers} />
      </Card>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">My leave requests</h2>
        <LeaveRequestList requests={leaves.items} viewer="student" />
      </section>
      <p className="text-xs text-slate-500">Showing {monthLabel(month)} in the calendar.</p>
    </>
  );
}
