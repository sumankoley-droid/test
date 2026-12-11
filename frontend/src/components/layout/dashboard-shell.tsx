import type { ReactNode } from "react";

import { SidebarNav, type NavGroup } from "./sidebar-nav";

export function DashboardShell({
  area,
  userName,
  nav,
  children,
}: {
  area: string;
  userName: string;
  nav: NavGroup[];
  children: ReactNode;
}) {
  return (
    <div className="mx-auto grid max-w-7xl gap-6 px-4 py-8 md:grid-cols-[210px_1fr]">
      <aside className="space-y-4">
        <div className="px-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{area}</p>
          <p className="font-medium">{userName}</p>
        </div>
        <SidebarNav groups={nav} />
      </aside>
      <section className="min-w-0 space-y-6">{children}</section>
    </div>
  );
}
