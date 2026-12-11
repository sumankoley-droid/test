import { Bell, BookOpen, Clock, Video } from "lucide-react";
import Link from "next/link";

import { AgendaList } from "@/components/dashboard/agenda";
import { buttonClass } from "@/components/ui/button";
import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { getCurrentUser } from "@/lib/auth";
import type { Booking, BookingStatus, Page } from "@/types/api";
import type { ClassSummary } from "@/types/classes";
import type { StudentExamCard } from "@/types/exams";

export default async function StudentDashboard() {
  const [user, bookings, unread, classes, tests] = await Promise.all([
    getCurrentUser(),
    serverApi<Page<Booking>>("/bookings?page_size=100"),
    serverApi<{ unread: number }>("/notifications/unread-count"),
    serverApi<Page<ClassSummary>>("/classes?view=today&page_size=20"),
    serverApi<StudentExamCard[]>("/exams/mine?tab=available"),
  ]);
  const count = (status: BookingStatus) => bookings.items.filter((b) => b.status === status).length;
  const icon = "size-[1.125rem]";

  return (
    <>
      <PageHeader
        title={`Hello, ${user?.name.split(" ")[0] ?? "there"}`}
        description="Your classes and tests for today, and where your tuition stands."
        actions={
          <Link href="/tutors" className={buttonClass("primary")}>
            Find a tutor
          </Link>
        }
      />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label="Classes today" value={classes.items.length} icon={<Video className={icon} aria-hidden="true" />} />
        <StatCard label="Active tuitions" value={count("accepted")} icon={<BookOpen className={icon} aria-hidden="true" />} />
        <StatCard label="Pending requests" value={count("pending")} icon={<Clock className={icon} aria-hidden="true" />} />
        <StatCard label="Unread notifications" value={unread.unread} icon={<Bell className={icon} aria-hidden="true" />} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <AgendaList
          title="Today's classes"
          emptyText="No classes today. Your teachers' upcoming classes appear under My classes."
          rows={classes.items.map((c) => ({
            key: c.id,
            time: c.starts_at,
            title: c.title,
            detail: `${c.subject} with ${c.teacher_name}`,
            href: "/student/classes",
            action: "Open",
          }))}
        />
        <AgendaList
          title="Tests you can take now"
          emptyText="No tests are open right now."
          rows={tests.map((t) => ({
            key: t.id,
            title: t.title,
            detail: `${t.subject}, ${t.duration_minutes} minutes, ${t.teacher_name}`,
            href: `/student/tests/${t.id}`,
            action: t.in_progress_attempt_id ? "Resume" : "Start",
          }))}
        />
      </div>
    </>
  );
}
