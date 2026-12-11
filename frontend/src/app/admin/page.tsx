import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { DashboardStats } from "@/types/api";

export default async function AdminDashboard() {
  const stats = await serverApi<DashboardStats>("/admin/dashboard");
  return (
    <>
      <PageHeader
        title="Admin dashboard"
        actions={
          stats.pending_teachers > 0 && (
            <Link href="/admin/teachers?status=pending" className={buttonClass("primary")}>
              Review {stats.pending_teachers} pending
            </Link>
          )
        }
      />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Teachers awaiting verification" value={stats.pending_teachers} />
        <StatCard label="Verified teachers" value={stats.approved_teachers} />
        <StatCard label="Students" value={stats.students} />
        <StatCard label="Active bookings" value={stats.active_bookings} />
        <StatCard label="All bookings" value={stats.total_bookings} />
      </div>
    </>
  );
}
