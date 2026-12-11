import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/admin", label: "Dashboard", icon: "dashboard" },
      { href: "/admin/settings", label: "Settings", icon: "settings" },
    ],
  },
  {
    title: "People",
    items: [
      { href: "/admin/teachers", label: "Teachers", icon: "teachers" },
      { href: "/admin/students", label: "Students", icon: "students" },
    ],
  },
  {
    title: "Activity",
    items: [
      { href: "/admin/bookings", label: "Bookings", icon: "bookings" },
      { href: "/admin/classes", label: "Classes", icon: "classes" },
      { href: "/admin/attendance", label: "Attendance", icon: "attendance" },
      { href: "/admin/tests", label: "Tests and results", icon: "tests" },
    ],
  },
  {
    title: "Certificates",
    items: [
      { href: "/admin/certificates", label: "Certificates", icon: "certificates" },
      { href: "/admin/certificate-templates", label: "Templates", icon: "templates" },
    ],
  },
  {
    title: "Finance",
    items: [
      { href: "/admin/finance", label: "Finance dashboard", icon: "finance" },
      { href: "/admin/payments", label: "Payments", icon: "payments" },
      { href: "/admin/refunds", label: "Refunds", icon: "refunds" },
      { href: "/admin/payouts", label: "Teacher payouts", icon: "payouts" },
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
