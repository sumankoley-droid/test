"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { Batch, TeacherStudent } from "@/types/api";

export function BatchManager({ batches, students }: { batches: Batch[]; students: TeacherStudent[] }) {
  const [editing, setEditing] = useState<Batch | "new" | null>(null);

  return (
    <div className="space-y-4">
      {editing ? (
        <BatchForm
          batch={editing === "new" ? null : editing}
          students={students}
          onDone={() => setEditing(null)}
        />
      ) : (
        <Button onClick={() => setEditing("new")} disabled={students.length === 0}>
          New batch
        </Button>
      )}
      {students.length === 0 && (
        <Alert tone="info">Batches can include students once you have accepted their booking.</Alert>
      )}
      {batches.length === 0 ? (
        <EmptyState title="No batches yet">
          Group students to assign tests and invite them to classes in one step.
        </EmptyState>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {batches.map((batch) => (
            <li key={batch.id}>
              <Card className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-semibold">{batch.name}</h3>
                  <Button variant="ghost" onClick={() => setEditing(batch)}>
                    Edit
                  </Button>
                </div>
                <p className="text-sm text-slate-600">
                  {batch.students.length === 0
                    ? "No students"
                    : batch.students.map((s) => s.name).join(", ")}
                </p>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function BatchForm({
  batch,
  students,
  onDone,
}: {
  batch: Batch | null;
  students: TeacherStudent[];
  onDone: () => void;
}) {
  const router = useRouter();
  const [selected, setSelected] = useState<number[]>(batch?.students.map((s) => s.id) ?? []);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function toggle(id: number) {
    setSelected((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name") ?? "");
    setBusy(true);
    setError(null);
    try {
      await api(batch ? `/batches/${batch.id}` : "/batches", {
        method: batch ? "PUT" : "POST",
        json: { name, student_ids: selected },
      });
      router.refresh();
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  async function remove() {
    if (!batch || !window.confirm(`Delete the batch "${batch.name}"?`)) return;
    setBusy(true);
    try {
      await api(`/batches/${batch.id}`, { method: "DELETE" });
      router.refresh();
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card>
      <form onSubmit={save} className="space-y-4">
        <h2 className="font-semibold">{batch ? "Edit batch" : "New batch"}</h2>
        {error && <Alert>{error}</Alert>}
        <Field label="Batch name">
          <Input name="name" required maxLength={100} defaultValue={batch?.name ?? ""} placeholder="e.g. Class 10 Maths, evening" />
        </Field>
        <fieldset>
          <legend className="text-sm font-medium text-slate-700">Students</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {students.map((student) => (
              <label key={student.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={selected.includes(student.id)} onChange={() => toggle(student.id)} />
                {student.name} <span className="text-slate-500">({student.subject})</span>
              </label>
            ))}
          </div>
        </fieldset>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>
            Save batch
          </Button>
          <Button variant="secondary" onClick={onDone} disabled={busy}>
            Cancel
          </Button>
          {batch && (
            <Button variant="danger" onClick={remove} disabled={busy} className="ml-auto">
              Delete
            </Button>
          )}
        </div>
      </form>
    </Card>
  );
}
