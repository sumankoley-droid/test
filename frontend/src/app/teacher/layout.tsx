import type { ReactNode } from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import type { NavGroup } from "@/components/layout/sidebar-nav";
import { requireUser } from "@/lib/auth";

const NAV: NavGroup[] = [
  {
    items: [
      { href: "/teacher", label: "Dashboard", icon: "dashboard" },
      { href: "/teacher/notifications", label: "Notifications", icon: "notifications" },
    ],
  },
  {
    title: "Students",
    items: [
      { href: "/teacher/bookings", label: "Booking requests", icon: "bookings" },
      { href: "/teacher/batches", label: "Batches", icon: "batches" },
      { href: "/teacher/leave-requests", label: "Leave requests", icon: "leave" },
    ],
  },
  {
    title: "Teaching",
    items: [
      { href: "/teacher/classes", label: "Classes", icon: "classes" },
      { href: "/teacher/attendance", label: "Attendance", icon: "attendance" },
      { href: "/teacher/tests", label: "Tests", icon: "tests" },
      { href: "/teacher/question-bank", label: "Question bank", icon: "questions" },
      { href: "/teacher/evaluations", label: "Pending evaluation", icon: "evaluations" },
      { href: "/teacher/certificates", label: "Certificates", icon: "certificates" },
    ],
  },
  {
    title: "Earnings",
    items: [
      { href: "/teacher/earnings", label: "My earnings", icon: "earnings" },
      { href: "/teacher/bank-details", label: "Bank details", icon: "bank" },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/teacher/profile", label: "Edit profile", icon: "profile" },
      { href: "/teacher/integrations", label: "Meet and Zoom", icon: "integrations" },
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
