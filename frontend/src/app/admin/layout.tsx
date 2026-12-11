import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/admin", label: "Dashboard" },
      { href: "/admin/settings", label: "Settings" },
    ],
  },
  {
    title: "People",
    items: [
      { href: "/admin/teachers", label: "Teachers" },
      { href: "/admin/students", label: "Students" },
    ],
  },
  {
    title: "Activity",
    items: [
      { href: "/admin/bookings", label: "Bookings" },
      { href: "/admin/classes", label: "Classes" },
      { href: "/admin/attendance", label: "Attendance" },
      { href: "/admin/tests", label: "Tests and results" },
    ],
  },
  {
    title: "Certificates",
    items: [
      { href: "/admin/certificates", label: "Certificates" },
      { href: "/admin/certificate-templates", label: "Templates" },
    ],
  },
  {
    title: "Finance",
    items: [
      { href: "/admin/finance", label: "Finance dashboard" },
      { href: "/admin/payments", label: "Payments" },
      { href: "/admin/refunds", label: "Refunds" },
      { href: "/admin/payouts", label: "Teacher payouts" },
    ],
  },
];

export default async function AdminLayout({ children }: { children: ReactNode }) {
  const user = await requireUser("admin");
  return (
    <DashboardShell area="Admin" userName={user.name} nav={NAV}>
      {children}
    </DashboardShell>
  );
}
