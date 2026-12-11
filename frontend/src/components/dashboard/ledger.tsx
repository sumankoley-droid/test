import { ChevronRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

type LedgerRow = { label: string; value: ReactNode; hint?: string; href?: string; icon?: ReactNode };

/** Figures written as a ledger: label on the left, value on the right, each row links onward. */
export function LedgerPanel({ title, rows }: { title: string; rows: LedgerRow[] }) {
  return (
    <section className="rounded-xl border border-slate-200/90 bg-white">
      <h2 className="border-b border-slate-100 px-5 py-3.5 font-semibold">{title}</h2>
      <ul className="divide-y divide-slate-100">
        {rows.map((row) => {
          const inner = (
            <>
              {row.icon && (
                <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-600">
                  {row.icon}
                </span>
              )}
              <span className="min-w-0 flex-1">
                <span className="block text-sm text-slate-700">{row.label}</span>
                {row.hint && <span className="block text-xs text-slate-500">{row.hint}</span>}
              </span>
              <span className="text-xl font-semibold text-slate-900 tabular-nums">{row.value}</span>
              {row.href && <ChevronRight className="size-4 shrink-0 text-slate-400" aria-hidden="true" />}
            </>
          );
          return (
            <li key={row.label}>
              {row.href ? (
                <Link href={row.href} className="flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-slate-50">
                  {inner}
                </Link>
              ) : (
                <div className="flex items-center gap-4 px-5 py-3.5">{inner}</div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
