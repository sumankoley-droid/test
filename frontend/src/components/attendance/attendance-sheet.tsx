"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { AttendanceBadge } from "@/components/classes/badges";
import { ATTENDANCE_LABEL } from "@/components/classes/labels";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime, formatTime } from "@/lib/format";
import type { AttendanceSheet as Sheet, AttendanceSource, AttendanceStatus, ImportResult } from "@/types/attendance";

const STATUSES: AttendanceStatus[] = ["present", "late", "absent", "excused"];
const SOURCE_LABEL: Record<AttendanceSource, string> = {
  join: "Joined",
  qr: "QR code",
  teacher: "Teacher",
  admin: "Admin",
  import: "Meet/Zoom report",
  leave: "Leave",
  system: "Did not join",
};

/** Review and correct attendance (Section 17.2). Teachers: until the editing window closes. */
export function AttendanceSheetEditor({ sheet, isAdmin = false }: { sheet: Sheet; isAdmin?: boolean }) {
  const router = useRouter();
  const [changes, setChanges] = useState<Record<number, AttendanceStatus>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pending = Object.entries(changes);

  async function save() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api(`/attendance/classes/${sheet.class_id}`, {
        method: "PUT",
        json: { entries: pending.map(([student_id, status]) => ({ student_id: Number(student_id), status })) },
      });
      setChanges({});
      setNotice("Attendance saved.");
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function importReport() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api<ImportResult>(`/attendance/classes/${sheet.class_id}/import`, { method: "POST" });
      const unmatched = result.unmatched.length ? ` Not matched: ${result.unmatched.join(", ")}.` : "";
      setNotice(`Found ${result.matched} invited students in the report; ${result.updated} updated.${unmatched}`);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const { summary } = sheet;
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">Attendance</h2>
          <p className="text-sm text-slate-600">
            {summary.present} present · {summary.late} late · {summary.absent} absent · {summary.excused} excused
            {summary.percent !== null ? ` · ${summary.percent}%` : ""}
          </p>
        </div>
        {sheet.has_provider_report && sheet.can_edit && (
          <Button variant="secondary" onClick={importReport} disabled={busy}>
            Import from Meet or Zoom
          </Button>
        )}
      </div>
      {!sheet.can_edit && (
        <Alert tone="info">
          {sheet.status === "scheduled"
            ? "Attendance can be marked once the class starts."
            : isAdmin
              ? "This class cannot be edited."
              : `The editing window closed${sheet.edit_deadline ? ` on ${formatDateTime(sheet.edit_deadline)}` : ""}. Ask the admin to correct attendance.`}
        </Alert>
      )}
      {sheet.can_edit && sheet.edit_deadline && !isAdmin && (
        <p className="text-xs text-slate-500">You can change attendance until {formatDateTime(sheet.edit_deadline)}.</p>
      )}
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="success">{notice}</Alert>}
      {sheet.entries.length === 0 ? (
        <p className="text-sm text-slate-600">No students are invited to this class.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
              <tr>
                <th className="py-2 pr-4">Student</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Joined</th>
                <th className="py-2 pr-4">Marked by</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sheet.entries.map((entry) => (
                <tr key={entry.student_id}>
                  <td className="py-2 pr-4">
                    <p className="font-medium">{entry.name}</p>
                    <p className="text-xs text-slate-500">{entry.email}</p>
                  </td>
                  <td className="py-2 pr-4">
                    {sheet.can_edit ? (
                      <select
                        aria-label={`Attendance for ${entry.name}`}
                        className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-sm"
                        value={changes[entry.student_id] ?? entry.status ?? ""}
                        onChange={(e) =>
                          setChanges((c) => ({ ...c, [entry.student_id]: e.target.value as AttendanceStatus }))
                        }
                      >
                        <option value="" disabled>
                          Not marked
                        </option>
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {ATTENDANCE_LABEL[s]}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <AttendanceBadge status={entry.status} />
                    )}
                  </td>
                  <td className="py-2 pr-4 text-slate-600">{entry.join_time ? formatTime(entry.join_time) : "—"}</td>
                  <td className="py-2 pr-4 text-slate-600">{entry.source ? SOURCE_LABEL[entry.source] : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {sheet.can_edit && (
        <Button onClick={save} disabled={busy || pending.length === 0}>
          {pending.length ? `Save ${pending.length} change${pending.length > 1 ? "s" : ""}` : "No changes"}
        </Button>
      )}
    </Card>
  );
}
