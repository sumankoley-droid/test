import Link from "next/link";

import { WEEKDAY_HEADERS, monthLabel, monthWeeks, shiftMonth } from "@/components/classes/calendar-utils";
import { ATTENDANCE_DOT, ATTENDANCE_LABEL } from "@/components/classes/labels";
import { buttonClass } from "@/components/ui/button";
import { formatTime } from "@/lib/format";
import type { AttendanceStatus, CalendarEntry } from "@/types/attendance";

/** A month of attendance: one dot per class, coloured by status (Section 17.5). */
export function AttendanceCalendar({
  month,
  days,
  basePath,
}: {
  month: string;
  days: CalendarEntry[];
  basePath: string;
}) {
  const byDay = new Map<string, CalendarEntry[]>();
  for (const entry of days) byDay.set(entry.date, [...(byDay.get(entry.date) ?? []), entry]);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <Link className={buttonClass("secondary")} href={`${basePath}?month=${shiftMonth(month, -1)}`}>
          Previous
        </Link>
        <h2 className="text-lg font-semibold">{monthLabel(month)}</h2>
        <Link className={buttonClass("secondary")} href={`${basePath}?month=${shiftMonth(month, 1)}`}>
          Next
        </Link>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] table-fixed border-collapse text-sm">
          <thead>
            <tr>
              {WEEKDAY_HEADERS.map((d) => (
                <th key={d} className="pb-2 text-left text-xs font-medium text-slate-500">
                  {d}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {monthWeeks(month).map((week, i) => (
              <tr key={i}>
                {week.map((day, j) => (
                  <td key={j} className="h-16 border border-slate-200 bg-white p-1 align-top">
                    {day && (
                      <>
                        <p className="text-xs text-slate-500">{Number(day.slice(8))}</p>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {(byDay.get(day) ?? []).map((entry) => (
                            <span
                              key={entry.class_id}
                              title={`${formatTime(entry.starts_at)} ${entry.title} (${entry.teacher_name}): ${ATTENDANCE_LABEL[entry.status]}`}
                              className={`block size-3 rounded-full ${ATTENDANCE_DOT[entry.status]}`}
                            />
                          ))}
                        </div>
                      </>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="flex flex-wrap gap-4 text-xs text-slate-600">
        {(Object.keys(ATTENDANCE_DOT) as AttendanceStatus[]).map((status) => (
          <span key={status} className="flex items-center gap-1">
            <span className={`block size-3 rounded-full ${ATTENDANCE_DOT[status]}`} /> {ATTENDANCE_LABEL[status]}
          </span>
        ))}
      </p>
    </div>
  );
}
