import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/teacher", label: "Dashboard" },
      { href: "/teacher/notifications", label: "Notifications" },
    ],
  },
  {
    title: "Students",
    items: [
      { href: "/teacher/bookings", label: "Booking requests" },
      { href: "/teacher/batches", label: "Batches" },
      { href: "/teacher/leave-requests", label: "Leave requests" },
    ],
  },
  {
    title: "Teaching",
    items: [
      { href: "/teacher/classes", label: "Classes" },
      { href: "/teacher/attendance", label: "Attendance" },
      { href: "/teacher/tests", label: "Tests" },
      { href: "/teacher/question-bank", label: "Question bank" },
      { href: "/teacher/evaluations", label: "Pending evaluation" },
      { href: "/teacher/certificates", label: "Certificates" },
    ],
  },
  {
    title: "Earnings",
    items: [
      { href: "/teacher/earnings", label: "My earnings" },
      { href: "/teacher/bank-details", label: "Bank details" },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/teacher/profile", label: "Edit profile" },
      { href: "/teacher/integrations", label: "Meet and Zoom" },
    ],
  },
];

export default async function TeacherLayout({ children }: { children: ReactNode }) {
  const user = await requireUser("teacher");
  return (
    <DashboardShell area="Teacher" userName={user.name} nav={NAV}>
      {children}
    </DashboardShell>
  );
}
