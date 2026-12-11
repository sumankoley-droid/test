"use client";

import { useState } from "react";

import { ATTENDANCE_LABEL } from "@/components/classes/labels";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import type { AttendanceChange } from "@/types/attendance";

/** Every attendance change, with who made it and when (Section 17.6). Loaded on demand. */
export function ChangesLog({ classId }: { classId: number }) {
  const [changes, setChanges] = useState<AttendanceChange[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setChanges(await api<AttendanceChange[]>(`/attendance/classes/${classId}/changes`));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (error) return <Alert>{error}</Alert>;
  if (changes === null) {
    return (
      <Button variant="ghost" onClick={load}>
        Show change history
      </Button>
    );
  }
  if (changes.length === 0) return <p className="text-sm text-slate-600">No attendance changes yet.</p>;
  return (
    <ul className="space-y-1 text-sm">
      {changes.map((c) => (
        <li key={c.id} className="text-slate-700">
          <span className="text-slate-500">{formatDateTime(c.changed_at)}</span> · {c.student_name}:{" "}
          {c.old_status ? `${ATTENDANCE_LABEL[c.old_status]} → ` : ""}
          {ATTENDANCE_LABEL[c.new_status]} · by {c.changed_by_name ?? "the system"}
          {c.note ? ` (${c.note})` : ""}
        </li>
      ))}
    </ul>
  );
}
