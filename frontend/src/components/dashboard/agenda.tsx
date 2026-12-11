import Link from "next/link";
import type { ReactNode } from "react";

import { formatTime } from "@/lib/format";

/** A short list of what's on today, with a link per row. */
export function AgendaList({
  title,
  emptyText,
  rows,
  footer,
}: {
  title: string;
  emptyText: ReactNode;
  rows: { key: string | number; time?: string; title: string; detail: string; href: string; action: string }[];
  footer?: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-200/90 bg-white">
      <h2 className="border-b border-slate-100 px-5 py-3.5 font-semibold">{title}</h2>
      {rows.length === 0 ? (
        <p className="px-5 py-6 text-sm text-slate-600">{emptyText}</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {rows.map((row) => (
            <li key={row.key} className="flex items-center gap-4 px-5 py-3.5">
              {row.time && (
                <span className="w-16 shrink-0 text-sm font-semibold text-brand-700 tabular-nums">{formatTime(row.time)}</span>
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-slate-900">{row.title}</p>
                <p className="truncate text-sm text-slate-500">{row.detail}</p>
              </div>
              <Link href={row.href} className="shrink-0 text-sm font-medium text-brand-700 hover:underline">
                {row.action}
              </Link>
            </li>
          ))}
        </ul>
      )}
      {footer && <div className="border-t border-slate-100 px-5 py-3 text-sm">{footer}</div>}
    </section>
  );
}
