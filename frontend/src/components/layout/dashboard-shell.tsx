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
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:grid lg:grid-cols-[236px_minmax(0,1fr)] lg:gap-10">
      <aside className="border-b border-slate-200 py-4 lg:sticky lg:top-16 lg:h-[calc(100dvh-4rem)] lg:overflow-y-auto lg:border-b-0 lg:border-r lg:py-8 lg:pr-6">
        <SidebarNav groups={nav} area={area} userName={userName} />
      </aside>
      <section className="min-w-0 space-y-6 py-6 lg:py-8">{children}</section>
    </div>
  );
}
