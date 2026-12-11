import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { formatTime } from "@/lib/format";
import type { ClassSummary } from "@/types/classes";

import { WEEKDAY_HEADERS, localDateKey, monthLabel, monthWeeks, shiftMonth } from "./calendar-utils";
import { CLASS_STATUS_LABEL } from "./labels";

/** Month view of classes (Section 14.6). Navigation keeps `?view=calendar&month=YYYY-MM`. */
export function ClassCalendar({
  month,
  classes,
  basePath,
  linkBase,
}: {
  month: string;
  classes: ClassSummary[];
  basePath: string;
  linkBase: string;
}) {
  const byDay = new Map<string, ClassSummary[]>();
  for (const c of classes) {
    const key = localDateKey(c.starts_at);
    byDay.set(key, [...(byDay.get(key) ?? []), c]);
  }
  const today = localDateKey(new Date().toISOString());
  const monthHref = (delta: number) => `${basePath}?view=calendar&month=${shiftMonth(month, delta)}`;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <Link className={buttonClass("secondary")} href={monthHref(-1)}>
          Previous
        </Link>
        <h2 className="text-lg font-semibold">{monthLabel(month)}</h2>
        <Link className={buttonClass("secondary")} href={monthHref(1)}>
          Next
        </Link>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] table-fixed border-collapse text-sm">
          <thead>
            <tr>
              {WEEKDAY_HEADERS.map((day) => (
                <th key={day} className="pb-2 text-left text-xs font-medium text-slate-500">
                  {day}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {monthWeeks(month).map((week, weekIndex) => (
              <tr key={weekIndex}>
                {week.map((day, dayIndex) => (
                  <td key={dayIndex} className="h-24 border border-slate-200 bg-white p-1 align-top">
                    {day && (
                      <>
                        <p className={`text-xs ${day === today ? "font-semibold text-brand-700" : "text-slate-500"}`}>
                          {Number(day.slice(8))}
                        </p>
                        <ul className="mt-1 space-y-1">
                          {(byDay.get(day) ?? []).map((c) => (
                            <li key={c.id}>
                              <Link
                                href={`${linkBase}/${c.id}`}
                                title={`${c.title} · ${CLASS_STATUS_LABEL[c.status]}`}
                                className={`block truncate rounded px-1 py-0.5 text-xs ${
                                  c.status === "cancelled"
                                    ? "bg-red-50 text-red-700 line-through"
                                    : "bg-brand-50 text-brand-700 hover:bg-brand-100"
                                }`}
                              >
                                {formatTime(c.starts_at)} {c.title}
                              </Link>
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
