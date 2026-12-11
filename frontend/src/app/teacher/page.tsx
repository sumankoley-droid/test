import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { formatRating } from "@/lib/format";
import type { Booking, BookingStatus, Page, TeacherOwnProfile } from "@/types/api";

import { VerificationBanner } from "./verification-banner";

export default async function TeacherDashboard() {
  const [profile, bookings] = await Promise.all([
    serverApi<TeacherOwnProfile>("/teachers/me/profile"),
    serverApi<Page<Booking>>("/bookings?page_size=100"),
  ]);
  const count = (status: BookingStatus) => bookings.items.filter((b) => b.status === status).length;

  return (
    <>
      <PageHeader title="Dashboard" />
      <VerificationBanner profile={profile} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="New requests" value={count("pending")} />
        <StatCard label="Active students" value={count("accepted")} />
        <StatCard label="Completed" value={count("completed")} />
        <StatCard label="Rating" value={formatRating(profile.rating_avg, profile.rating_count)} />
      </div>
    </>
  );
}
