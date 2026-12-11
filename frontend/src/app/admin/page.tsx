import { BadgeCheck, BookOpen, GraduationCap, IndianRupee, Layers, UsersRound, Wallet } from "lucide-react";
import Link from "next/link";

import { LedgerPanel } from "@/components/dashboard/ledger";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { formatINR } from "@/lib/format";
import type { DashboardStats } from "@/types/api";
import type { FinanceSummary } from "@/types/payments";

export default async function AdminDashboard() {
  const [stats, finance] = await Promise.all([
    serverApi<DashboardStats>("/admin/dashboard"),
    serverApi<FinanceSummary>("/admin/finance/summary"),
  ]);
  const icon = "size-[1.125rem]";

  return (
    <>
      <PageHeader
        title="Admin dashboard"
        description="The verification queue, people, bookings and money across TutorNest."
        actions={
          <Link href="/admin/settings" className={buttonClass("secondary")}>
            Platform settings
          </Link>
        }
      />
      {stats.pending_teachers > 0 && (
        <Alert tone="warning">
          <span className="font-medium">
            {stats.pending_teachers} teacher{stats.pending_teachers === 1 ? " is" : "s are"} waiting for verification.
          </span>{" "}
          <Link href="/admin/teachers?status=pending" className="font-medium underline">
            Review them now
          </Link>
          .
        </Alert>
      )}
      <div className="grid gap-6 lg:grid-cols-2">
        <LedgerPanel
          title="People"
          rows={[
            {
              label: "Teachers waiting for verification",
              value: stats.pending_teachers,
              href: "/admin/teachers?status=pending",
              icon: <GraduationCap className={icon} aria-hidden="true" />,
            },
            {
              label: "Verified teachers",
              value: stats.approved_teachers,
              href: "/admin/teachers?status=approved",
              icon: <BadgeCheck className={icon} aria-hidden="true" />,
            },
            {
              label: "Students",
              value: stats.students,
              href: "/admin/students",
              icon: <UsersRound className={icon} aria-hidden="true" />,
            },
          ]}
        />
        <LedgerPanel
          title="Bookings and fees"
          rows={[
            {
              label: "Active bookings",
              hint: "Pending or accepted",
              value: stats.active_bookings,
              href: "/admin/bookings",
              icon: <BookOpen className={icon} aria-hidden="true" />,
            },
            {
              label: "All bookings",
              value: stats.total_bookings,
              href: "/admin/bookings",
              icon: <Layers className={icon} aria-hidden="true" />,
            },
            {
              label: "Fees collected",
              hint: `${formatINR(finance.commission_earned)} commission`,
              value: formatINR(finance.total_revenue),
              href: "/admin/finance",
              icon: <IndianRupee className={icon} aria-hidden="true" />,
            },
            {
              label: "Overdue fees",
              hint: `${finance.overdue_count} due${finance.overdue_count === 1 ? "" : "s"} overdue`,
              value: formatINR(finance.overdue_amount),
              href: "/admin/finance",
              icon: <Wallet className={icon} aria-hidden="true" />,
            },
          ]}
        />
      </div>
    </>
  );
}
