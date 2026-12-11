import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { getCurrentUser } from "@/lib/auth";
import type { Booking, BookingStatus, Page } from "@/types/api";

export default async function StudentDashboard() {
  const [user, bookings, unread] = await Promise.all([
    getCurrentUser(),
    serverApi<Page<Booking>>("/bookings?page_size=100"),
    serverApi<{ unread: number }>("/notifications/unread-count"),
  ]);
  const count = (status: BookingStatus) => bookings.items.filter((b) => b.status === status).length;

  return (
    <>
      <PageHeader
        title={`Hello, ${user?.name.split(" ")[0] ?? "there"}`}
        actions={
          <Link href="/tutors" className={buttonClass("primary")}>
            Find a tutor
          </Link>
        }
      />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Waiting for teacher" value={count("pending")} />
        <StatCard label="Active tuitions" value={count("accepted")} />
        <StatCard label="Completed" value={count("completed")} />
        <StatCard label="Unread notifications" value={unread.unread} />
      </div>
    </>
  );
}
