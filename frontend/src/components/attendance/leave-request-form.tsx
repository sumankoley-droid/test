"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import type { ClassSummary } from "@/types/classes";

/** Apply for leave for one class, or for one teacher's classes on a day (Section 17.4). */
export function LeaveRequestForm({
  classes,
  teachers,
  defaultClassId,
}: {
  classes: ClassSummary[];
  teachers: { id: number; name: string }[];
  defaultClassId?: number;
}) {
  const router = useRouter();
  const upcoming = classes.filter((c) => c.status === "scheduled");
  const [mode, setMode] = useState<"class" | "date">(upcoming.length > 0 ? "class" : "date");
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setBusy(true);
    setError(null);
    setSent(false);
    try {
      await api("/leave-requests", {
        method: "POST",
        json:
          mode === "class"
            ? { class_id: Number(form.get("class_id")), reason: form.get("reason") }
            : {
                teacher_id: Number(form.get("teacher_id")),
                leave_date: form.get("leave_date"),
                reason: form.get("reason"),
              },
      });
      formElement.reset();
      setSent(true);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (upcoming.length === 0 && teachers.length === 0) {
    return <p className="text-sm text-slate-600">You have no upcoming classes or active tuitions to apply for leave from.</p>;
  }
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {sent && <Alert tone="success">Leave request sent to your teacher.</Alert>}
      <fieldset className="flex flex-wrap gap-4 text-sm">
        <label className="flex items-center gap-2">
          <input type="radio" checked={mode === "class"} disabled={upcoming.length === 0} onChange={() => setMode("class")} />
          One class
        </label>
        <label className="flex items-center gap-2">
          <input type="radio" checked={mode === "date"} disabled={teachers.length === 0} onChange={() => setMode("date")} />
          A whole day with a teacher
        </label>
      </fieldset>
      {mode === "class" ? (
        <Field label="Class">
          <Select name="class_id" required defaultValue={defaultClassId ? String(defaultClassId) : undefined}>
            {upcoming.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} · {c.teacher_name} · {formatDateTime(c.starts_at)}
              </option>
            ))}
          </Select>
        </Field>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Teacher">
            <Select name="teacher_id" required>
              {teachers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Date">
            <Input name="leave_date" type="date" required />
          </Field>
        </div>
      )}
      <Field label="Reason">
        <Textarea name="reason" required minLength={5} maxLength={1000} rows={2} />
      </Field>
      <Button type="submit" disabled={busy}>
        {busy ? "Sending…" : "Apply for leave"}
      </Button>
    </form>
  );
}
