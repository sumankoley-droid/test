"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import type { Batch, TeacherStudent } from "@/types/api";
import type { AssignedStudent, ExamDetail } from "@/types/exams";

type Mode = "all" | "students" | "batches";

/** Assign and publish (6.1): all students, chosen students, or batches. */
export function ExamAssign({
  exam,
  students,
  batches,
  assigned,
}: {
  exam: ExamDetail;
  students: TeacherStudent[];
  batches: Batch[];
  assigned: AssignedStudent[];
}) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("all");
  const [studentIds, setStudentIds] = useState<number[]>([]);
  const [batchIds, setBatchIds] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const assignedIds = new Set(assigned.map((s) => s.id));
  const isDraft = exam.status === "draft";

  function toggle(list: number[], id: number): number[] {
    return list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
  }

  async function submit() {
    const audience = {
      all_students: mode === "all",
      student_ids: mode === "students" ? studentIds : [],
      batch_ids: mode === "batches" ? batchIds : [],
    };
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await api<{ newly_assigned: number }>(`/exams/${exam.id}/assign`, {
        method: "POST",
        json: { audience },
      });
      setMessage(
        result.newly_assigned === 0
          ? "Everyone chosen already has this test."
          : `${result.newly_assigned} student${result.newly_assigned === 1 ? "" : "s"} notified.`,
      );
      setStudentIds([]);
      setBatchIds([]);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (students.length === 0) {
    return <Alert tone="info">Tests go to students with an accepted or completed booking. You have none yet.</Alert>;
  }

  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {message && <Alert tone="success">{message}</Alert>}
      <div className="flex flex-wrap gap-4 text-sm">
        {(
          [
            ["all", "All my students"],
            ["students", "Chosen students"],
            ["batches", "Batches"],
          ] as const
        ).map(([value, label]) => (
          <label key={value} className="flex items-center gap-2">
            <input type="radio" checked={mode === value} onChange={() => setMode(value)} /> {label}
          </label>
        ))}
      </div>
      {mode === "students" && (
        <div className="grid gap-2 sm:grid-cols-2">
          {students.map((student) => (
            <label key={student.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                disabled={assignedIds.has(student.id)}
                checked={assignedIds.has(student.id) || studentIds.includes(student.id)}
                onChange={() => setStudentIds((c) => toggle(c, student.id))}
              />
              {student.name}
              {assignedIds.has(student.id) && <span className="text-xs text-slate-500">(assigned)</span>}
            </label>
          ))}
        </div>
      )}
      {mode === "batches" &&
        (batches.length === 0 ? (
          <p className="text-sm text-slate-600">You have no batches yet. Create them under Batches.</p>
        ) : (
          <div className="grid gap-2 sm:grid-cols-2">
            {batches.map((batch) => (
              <label key={batch.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={batchIds.includes(batch.id)} onChange={() => setBatchIds((c) => toggle(c, batch.id))} />
                {batch.name} <span className="text-slate-500">({batch.students.length})</span>
              </label>
            ))}
          </div>
        ))}
      <Button onClick={submit} disabled={busy}>
        {busy ? "Saving…" : isDraft ? "Publish and assign" : "Assign"}
      </Button>
      {assigned.length > 0 && (
        <p className="text-sm text-slate-600">
          Assigned to {assigned.length}: {assigned.map((s) => s.name).join(", ")}
        </p>
      )}
    </div>
  );
}
