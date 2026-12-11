import { ClipboardCheck, Inbox, Star, Users } from "lucide-react";
import Link from "next/link";

import { AgendaList } from "@/components/dashboard/agenda";
import { buttonClass } from "@/components/ui/button";
import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { formatRating } from "@/lib/format";
import type { Booking, BookingStatus, Page, TeacherOwnProfile } from "@/types/api";
import type { ClassSummary } from "@/types/classes";
import type { EvaluationItem } from "@/types/exams";

import { VerificationBanner } from "./verification-banner";

export default async function TeacherDashboard() {
  const [profile, bookings, classes, toMark] = await Promise.all([
    serverApi<TeacherOwnProfile>("/teachers/me/profile"),
    serverApi<Page<Booking>>("/bookings?page_size=100"),
    serverApi<Page<ClassSummary>>("/classes?view=today&page_size=20"),
    serverApi<EvaluationItem[]>("/exams/evaluations"),
  ]);
  const count = (status: BookingStatus) => bookings.items.filter((b) => b.status === status).length;
  const icon = "size-[1.125rem]";
  const approved = profile.status === "approved";

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Requests and answers waiting for you, and today's classes."
        actions={
          approved && (
            <Link href="/teacher/classes/new" className={buttonClass("primary")}>
              Schedule a class
            </Link>
          )
        }
      />
      <VerificationBanner profile={profile} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label="New requests" value={count("pending")} icon={<Inbox className={icon} aria-hidden="true" />} />
        <StatCard label="Active students" value={count("accepted")} icon={<Users className={icon} aria-hidden="true" />} />
        <StatCard
          label="Answers to mark"
          value={toMark.length}
          icon={<ClipboardCheck className={icon} aria-hidden="true" />}
        />
        <StatCard
          label="Rating"
          value={formatRating(profile.rating_avg, profile.rating_count)}
          icon={<Star className={icon} aria-hidden="true" />}
        />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <AgendaList
          title="Today's classes"
          emptyText="No classes today."
          rows={classes.items.map((c) => ({
            key: c.id,
            time: c.starts_at,
            title: c.title,
            detail: `${c.subject}, ${c.invitee_count} student${c.invitee_count === 1 ? "" : "s"}`,
            href: `/teacher/classes/${c.id}`,
            action: "Open",
          }))}
          footer={
            <Link href="/teacher/classes" className="font-medium text-brand-700 hover:underline">
              All classes and calendar
            </Link>
          }
        />
        <AgendaList
          title="Waiting for you"
          emptyText="Nothing is waiting for you."
          rows={[
            ...(count("pending") > 0
              ? [{ key: "requests", title: `${count("pending")} booking request${count("pending") === 1 ? "" : "s"}`, detail: "Accept or decline new students", href: "/teacher/bookings", action: "Review" }]
              : []),
            ...(toMark.length > 0
              ? [{ key: "marking", title: `${toMark.length} answer${toMark.length === 1 ? "" : "s"} to mark`, detail: "Written and file answers from tests", href: "/teacher/evaluations", action: "Mark" }]
              : []),
          ]}
        />
      </div>
    </>
  );
}
