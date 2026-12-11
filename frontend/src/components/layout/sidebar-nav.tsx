"use client";

import {
  Award,
  Banknote,
  Bell,
  BookOpen,
  CalendarCheck,
  CalendarDays,
  ChartLine,
  ClipboardCheck,
  ClipboardList,
  GraduationCap,
  HandCoins,
  Landmark,
  LayoutDashboard,
  Library,
  type LucideIcon,
  Menu,
  Plug,
  Receipt,
  Search,
  Settings,
  Stamp,
  Undo2,
  UserRound,
  Users,
  UsersRound,
  Video,
  Wallet,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { Avatar } from "@/components/ui/avatar";

/** Icon names a layout can use (layouts are server components, so they pass names, not icons). */
export const NAV_ICONS = {
  dashboard: LayoutDashboard,
  notifications: Bell,
  classes: Video,
  tests: ClipboardList,
  progress: ChartLine,
  attendance: CalendarCheck,
  certificates: Award,
  search: Search,
  bookings: BookOpen,
  fees: Wallet,
  payments: Receipt,
  batches: Users,
  leave: CalendarDays,
  questions: Library,
  evaluations: ClipboardCheck,
  earnings: HandCoins,
  bank: Landmark,
  profile: UserRound,
  integrations: Plug,
  settings: Settings,
  teachers: GraduationCap,
  students: UsersRound,
  finance: ChartLine,
  refunds: Undo2,
  payouts: Banknote,
  templates: Stamp,
} satisfies Record<string, LucideIcon>;

export type NavItem = { href: string; label: string; icon?: keyof typeof NAV_ICONS };
export type NavGroup = { title?: string; items: NavItem[] };

function isActive(pathname: string, href: string): boolean {
  // An area's home ("/student") is active only on itself; deeper links also on sub-pages.
  const isAreaHome = href.split("/").length <= 2;
  return pathname === href || (!isAreaHome && pathname.startsWith(`${href}/`));
}

export function SidebarNav({ groups, area, userName }: { groups: NavGroup[]; area: string; userName: string }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const current = groups.flatMap((g) => g.items).find((item) => isActive(pathname, item.href));

  // Close the phone menu after navigating.
  useEffect(() => setOpen(false), [pathname]);

  return (
    <div>
      <div className="flex items-center gap-3 px-2 py-1">
        <Avatar name={userName} size="md" />
        <div className="min-w-0 leading-tight">
          <p className="truncate text-sm font-semibold text-slate-900">{userName}</p>
          <p className="text-xs text-slate-500">{area}</p>
        </div>
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          aria-controls="area-nav"
          className="ml-auto inline-flex h-9 items-center gap-2 rounded-md border border-slate-300 bg-white px-3 text-sm font-medium text-slate-700 lg:hidden"
        >
          {open ? <X className="size-4" aria-hidden="true" /> : <Menu className="size-4" aria-hidden="true" />}
          {current?.label ?? "Menu"}
        </button>
      </div>

      <nav
        id="area-nav"
        aria-label={`${area} navigation`}
        className={`${open ? "block" : "hidden"} mt-4 space-y-5 rounded-xl border border-slate-200 bg-white p-2 lg:mt-6 lg:block lg:border-0 lg:bg-transparent lg:p-0`}
      >
        {groups.map((group, index) => (
          <div key={group.title ?? index}>
            {group.title && <p className="mb-1 px-3 text-xs font-medium text-slate-500">{group.title}</p>}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active = isActive(pathname, item.href);
                const Icon = item.icon ? NAV_ICONS[item.icon] : null;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      className={`relative flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                        active
                          ? "bg-white font-medium text-brand-700 shadow-[0_1px_2px_rgb(15_23_42/0.06)] ring-1 ring-slate-200 before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-full before:bg-brand-600"
                          : "text-slate-600 hover:bg-slate-900/[0.04] hover:text-slate-900"
                      }`}
                    >
                      {Icon && (
                        <Icon
                          className={`size-[1.0625rem] shrink-0 ${active ? "text-brand-600" : "text-slate-400"}`}
                          aria-hidden="true"
                        />
                      )}
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
    </div>
  );
}
