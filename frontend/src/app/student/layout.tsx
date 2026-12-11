import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/student", label: "Dashboard", icon: "dashboard" },
      { href: "/student/notifications", label: "Notifications", icon: "notifications" },
    ],
  },
  {
    title: "Learning",
    items: [
      { href: "/student/classes", label: "My classes", icon: "classes" },
      { href: "/student/tests", label: "My tests", icon: "tests" },
      { href: "/student/progress", label: "My progress", icon: "progress" },
      { href: "/student/attendance", label: "My attendance", icon: "attendance" },
      { href: "/student/certificates", label: "My certificates", icon: "certificates" },
    ],
  },
  {
    title: "Tuition",
    items: [
      { href: "/tutors", label: "Find tutors", icon: "search" },
      { href: "/student/bookings", label: "My bookings", icon: "bookings" },
      { href: "/student/fees", label: "My fees", icon: "fees" },
      { href: "/student/payments", label: "Payment history", icon: "payments" },
    ],
  },
];

export default async function StudentLayout({ children }: { children: ReactNode }) {
  const user = await requireUser("student");
  return (
    <DashboardShell area="Student" userName={user.name} nav={NAV}>
      {children}
    </DashboardShell>
  );
}
