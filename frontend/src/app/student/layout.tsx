import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/student", label: "Dashboard" },
      { href: "/student/notifications", label: "Notifications" },
    ],
  },
  {
    title: "Learning",
    items: [
      { href: "/student/classes", label: "My classes" },
      { href: "/student/tests", label: "My tests" },
      { href: "/student/progress", label: "My progress" },
      { href: "/student/attendance", label: "My attendance" },
      { href: "/student/certificates", label: "My certificates" },
    ],
  },
  {
    title: "Tuition",
    items: [
      { href: "/tutors", label: "Find tutors" },
      { href: "/student/bookings", label: "My bookings" },
      { href: "/student/fees", label: "My fees" },
      { href: "/student/payments", label: "Payment history" },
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
