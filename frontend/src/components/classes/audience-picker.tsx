"use client";

import type { Audience, Batch, TeacherStudent } from "@/types/api";

/** Who to invite: all students, chosen students, and/or batches. Classes need an Accepted
 * booking, so students whose tuition is completed are not offered. */
export function AudiencePicker({
  students,
  batches,
  value,
  onChange,
}: {
  students: TeacherStudent[];
  batches: Batch[];
  value: Audience;
  onChange: (value: Audience) => void;
}) {
  const eligible = students.filter((s) => s.booking_status === "accepted");
  const toggle = (list: number[], id: number) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id];

  if (eligible.length === 0) {
    return (
      <p className="text-sm text-slate-600">
        You can invite students once you have accepted their booking requests.
      </p>
    );
  }
  return (
    <div className="space-y-3">
      <label className="flex items-center gap-2 text-sm font-medium">
        <input
          type="checkbox"
          checked={value.all_students}
          onChange={(e) => onChange({ ...value, all_students: e.target.checked })}
        />
        All my students ({eligible.length})
      </label>
      {!value.all_students && (
        <>
          {batches.length > 0 && (
            <fieldset>
              <legend className="text-xs font-semibold uppercase tracking-wide text-slate-500">Batches</legend>
              <div className="mt-1 flex flex-wrap gap-3">
                {batches.map((batch) => (
                  <label key={batch.id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={value.batch_ids.includes(batch.id)}
                      onChange={() => onChange({ ...value, batch_ids: toggle(value.batch_ids, batch.id) })}
                    />
                    {batch.name} <span className="text-slate-500">({batch.students.length})</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <fieldset>
            <legend className="text-xs font-semibold uppercase tracking-wide text-slate-500">Students</legend>
            <div className="mt-1 grid gap-2 sm:grid-cols-2">
              {eligible.map((student) => (
                <label key={student.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={value.student_ids.includes(student.id)}
                    onChange={() => onChange({ ...value, student_ids: toggle(value.student_ids, student.id) })}
                  />
                  {student.name} <span className="text-slate-500">({student.subject})</span>
                </label>
              ))}
            </div>
          </fieldset>
        </>
      )}
    </div>
  );
}
