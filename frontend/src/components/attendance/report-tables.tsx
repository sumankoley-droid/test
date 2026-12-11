import Link from "next/link";
import type { ReactNode } from "react";

import { EmptyState } from "@/components/ui/card";
import { formatDateTime } from "@/lib/format";
import type { AttendanceSummary, ClassAttendanceRow, StudentAttendanceRow } from "@/types/attendance";

import { percentText } from "./summary-cards";

const TH = "px-4 py-3";
const TD = "px-4 py-2";

function Counts({ summary }: { summary: AttendanceSummary }) {
  return (
    <>
      <td className={TD}>{summary.held}</td>
      <td className={TD}>{summary.present}</td>
      <td className={TD}>{summary.late}</td>
      <td className={TD}>{summary.absent}</td>
      <td className={TD}>{summary.excused}</td>
    </>
  );
}

function CountHeaders({ held = "Classes" }: { held?: string }) {
  return (
    <>
      <th className={TH}>{held}</th>
      <th className={TH}>Present</th>
      <th className={TH}>Late</th>
      <th className={TH}>Absent</th>
      <th className={TH}>Excused</th>
    </>
  );
}

function Table({ children }: { children: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left text-sm">{children}</table>
    </div>
  );
}

/** Student-wise attendance %, with students below the minimum highlighted. */
export function StudentAttendanceTable({ rows }: { rows: StudentAttendanceRow[] }) {
  if (rows.length === 0) return <EmptyState title="No completed classes yet" />;
  return (
    <Table>
      <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
        <tr>
          <th className={TH}>Student</th>
          <CountHeaders />
          <th className={TH}>Attendance</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((row) => (
          <tr key={row.student_id} className={row.below_minimum ? "bg-red-50/60" : undefined}>
            <td className={TD}>
              <p className="font-medium">{row.name}</p>
              <p className="text-xs text-slate-500">{row.email}</p>
            </td>
            <Counts summary={row.summary} />
            <td className={`${TD} font-semibold ${row.below_minimum ? "text-red-700" : ""}`}>
              {percentText(row.summary)}
              {row.below_minimum && <span className="ml-1 text-xs font-normal">below minimum</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

/** Class-wise attendance lists. */
export function ClassAttendanceTable({ rows, linkBase }: { rows: ClassAttendanceRow[]; linkBase: string }) {
  if (rows.length === 0) return <EmptyState title="No completed classes yet" />;
  return (
    <Table>
      <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
        <tr>
          <th className={TH}>Class</th>
          <CountHeaders held="Invited" />
          <th className={TH}>Attendance</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((row) => (
          <tr key={row.class_id}>
            <td className={TD}>
              <Link href={`${linkBase}/${row.class_id}`} className="font-medium text-brand-700 hover:underline">
                {row.title}
              </Link>
              <p className="text-xs text-slate-500">
                {row.subject} · {formatDateTime(row.starts_at)}
              </p>
            </td>
            <Counts summary={row.summary} />
            <td className={`${TD} font-semibold`}>{percentText(row.summary)}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

/** Admin overview by teacher. */
export function TeacherAttendanceTable({
  rows,
}: {
  rows: { teacher_id: number; name: string; classes_held: number; summary: AttendanceSummary }[];
}) {
  if (rows.length === 0) return <EmptyState title="No completed classes yet" />;
  return (
    <Table>
      <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
        <tr>
          <th className={TH}>Teacher</th>
          <th className={TH}>Classes held</th>
          <CountHeaders held="Student places" />
          <th className={TH}>Attendance</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((row) => (
          <tr key={row.teacher_id}>
            <td className={`${TD} font-medium`}>{row.name}</td>
            <td className={TD}>{row.classes_held}</td>
            <Counts summary={row.summary} />
            <td className={`${TD} font-semibold`}>{percentText(row.summary)}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
