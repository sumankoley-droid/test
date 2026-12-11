"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Input, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import { QUESTION_TYPE_LABEL, formatMarks, type EvaluationItem, type GradeResult } from "@/types/exams";

/** Pending Evaluation (6.3): short, long and file answers waiting for marks. */
export function EvaluationList({ items }: { items: EvaluationItem[] }) {
  if (items.length === 0) {
    return <EmptyState title="Nothing to mark">Written and file answers appear here when students submit.</EmptyState>;
  }
  return (
    <ul className="space-y-4">
      {items.map((item) => (
        <li key={item.answer_id}>
          <GradeCard item={item} />
        </li>
      ))}
    </ul>
  );
}

function GradeCard({ item }: { item: EvaluationItem }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await api<GradeResult>(`/exams/answers/${item.answer_id}/grade`, {
        method: "PUT",
        json: { marks: String(form.get("marks") ?? "0"), comment: String(form.get("comment") ?? "") || null },
      });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2 text-sm">
        <div>
          <p className="font-semibold">{item.student_name}</p>
          <p className="text-slate-600">
            {item.exam_title} · submitted {formatDateTime(item.submitted_at)}
          </p>
        </div>
        <span className="text-xs text-slate-500">
          {QUESTION_TYPE_LABEL[item.question_type]} · out of {formatMarks(item.max_marks)}
        </span>
      </div>
      <p className="whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm">{item.question_text}</p>
      {item.text_answer && <p className="whitespace-pre-line border-l-4 border-brand-100 pl-3 text-sm">{item.text_answer}</p>}
      {item.file_name && (
        <a
          href={`/api/v1/exams/answers/${item.answer_id}/file`}
          target="_blank"
          rel="noreferrer"
          className="text-sm text-brand-700 underline"
        >
          Open {item.file_name}
        </a>
      )}
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="grid items-end gap-3 sm:grid-cols-[120px_1fr_auto]">
        <Field label="Marks">
          <Input name="marks" type="number" min={0} max={Number(item.max_marks)} step={0.25} required defaultValue={item.marks_awarded ?? ""} />
        </Field>
        <Field label="Comment (optional)">
          <Textarea name="comment" rows={1} maxLength={2000} defaultValue={item.teacher_comment ?? ""} />
        </Field>
        <Button type="submit" disabled={busy}>
          Save marks
        </Button>
      </form>
    </Card>
  );
}
