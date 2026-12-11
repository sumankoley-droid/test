"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export type NavItem = { href: string; label: string };
export type NavGroup = { title?: string; items: NavItem[] };

export function SidebarNav({ groups }: { groups: NavGroup[] }) {
  const pathname = usePathname();
  return (
    <nav className="flex gap-4 overflow-x-auto md:flex-col md:gap-5">
      {groups.map((group, index) => (
        <div key={group.title ?? index} className="flex gap-1 md:flex-col">
          {group.title && (
            <p className="hidden px-3 text-xs font-semibold uppercase tracking-wide text-slate-400 md:block">
              {group.title}
            </p>
          )}
          {group.items.map((item) => {
            // An area's home ("/student") is active only on itself; deeper links also on sub-pages.
            const isAreaHome = item.href.split("/").length <= 2;
            const active =
              pathname === item.href || (!isAreaHome && pathname.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-sm ${
                  active ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
