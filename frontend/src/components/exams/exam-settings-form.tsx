"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { fromDateTimeLocal } from "@/lib/format";
import type { ExamDetail, ResultRelease } from "@/types/exams";

import { DateTimeInput } from "./datetime-input";

/** Test settings exactly as Section 6.1. Creates a draft, or updates one before it opens. */
export function ExamSettingsForm({ exam }: { exam?: ExamDetail }) {
  const router = useRouter();
  const [negative, setNegative] = useState(exam?.negative_marking ?? false);
  const [reattempts, setReattempts] = useState((exam?.max_attempts ?? 1) > 1);
  const [limitTabs, setLimitTabs] = useState(exam?.max_tab_switches != null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const startsAt = text("starts_at");
    const endsAt = text("ends_at");
    if (!startsAt || !endsAt) {
      setError("Choose when the test opens and closes.");
      return;
    }
    const body = {
      title: text("title"),
      subject: text("subject"),
      chapter: text("chapter") || null,
      instructions: text("instructions") || null,
      duration_minutes: Number(text("duration_minutes")),
      starts_at: fromDateTimeLocal(startsAt),
      ends_at: fromDateTimeLocal(endsAt),
      pass_marks: text("pass_marks") || "0",
      negative_marking: negative,
      negative_marks_per_wrong: negative ? text("negative_marks_per_wrong") || "0" : "0",
      shuffle_questions: form.get("shuffle_questions") === "on",
      shuffle_options: form.get("shuffle_options") === "on",
      result_release: text("result_release") as ResultRelease,
      show_correct_answers: form.get("show_correct_answers") === "on",
      max_attempts: reattempts ? Number(text("max_attempts")) : 1,
      max_tab_switches: limitTabs ? Number(text("max_tab_switches")) : null,
    };
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      const result = await api<ExamDetail>(exam ? `/exams/${exam.id}` : "/exams", {
        method: exam ? "PUT" : "POST",
        json: body,
      });
      if (exam) {
        setSaved(true);
        router.refresh();
      } else {
        router.push(`/teacher/tests/${result.id}`);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Settings saved.</Alert>}
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Title">
          <Input name="title" required minLength={2} maxLength={200} defaultValue={exam?.title ?? ""} />
        </Field>
        <Field label="Subject">
          <Input name="subject" required maxLength={100} defaultValue={exam?.subject ?? ""} />
        </Field>
        <Field label="Chapter (optional)">
          <Input name="chapter" maxLength={150} defaultValue={exam?.chapter ?? ""} />
        </Field>
      </div>
      <Field label="Instructions for students">
        <Textarea name="instructions" rows={3} maxLength={5000} defaultValue={exam?.instructions ?? ""} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-4">
        <Field label="Opens at">
          <DateTimeInput name="starts_at" value={exam?.starts_at} required />
        </Field>
        <Field label="Closes at">
          <DateTimeInput name="ends_at" value={exam?.ends_at} required />
        </Field>
        <Field label="Duration (minutes)" hint="Each student's timer">
          <Input name="duration_minutes" type="number" min={1} max={600} required defaultValue={exam?.duration_minutes ?? 30} />
        </Field>
        <Field label="Pass marks" hint={exam ? `Out of ${Number(exam.total_marks)}` : "Total = sum of question marks"}>
          <Input name="pass_marks" type="number" min={0} step={0.25} required defaultValue={exam?.pass_marks ?? "0"} />
        </Field>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <fieldset className="space-y-3 rounded-lg border border-slate-200 p-4">
          <legend className="px-1 text-sm font-medium text-slate-700">Marking and results</legend>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={negative} onChange={(e) => setNegative(e.target.checked)} /> Negative
            marking
          </label>
          {negative && (
            <Field label="Marks deducted per wrong answer">
              <Input
                name="negative_marks_per_wrong"
                type="number"
                min={0.25}
                step={0.25}
                required
                defaultValue={exam?.negative_marks_per_wrong ?? "0.25"}
              />
            </Field>
          )}
          <Field label="Show results">
            <Select name="result_release" defaultValue={exam?.result_release ?? "instant"}>
              <option value="instant">Instantly, once marked</option>
              <option value="on_publish">After I publish them</option>
            </Select>
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="show_correct_answers" defaultChecked={exam?.show_correct_answers ?? true} />{" "}
            Students can see the correct answers in the review
          </label>
        </fieldset>

        <fieldset className="space-y-3 rounded-lg border border-slate-200 p-4">
          <legend className="px-1 text-sm font-medium text-slate-700">Attempts and anti-cheating</legend>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={reattempts} onChange={(e) => setReattempts(e.target.checked)} /> Allow
            re-attempts
          </label>
          {reattempts && (
            <Field label="Attempts allowed">
              <Input name="max_attempts" type="number" min={2} max={10} required defaultValue={Math.max(2, exam?.max_attempts ?? 2)} />
            </Field>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="shuffle_questions" defaultChecked={exam?.shuffle_questions ?? false} /> Shuffle
            questions for each student
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="shuffle_options" defaultChecked={exam?.shuffle_options ?? false} /> Shuffle
            options
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={limitTabs} onChange={(e) => setLimitTabs(e.target.checked)} /> Submit
            automatically after repeated tab switches
          </label>
          {limitTabs && (
            <Field label="Tab switches allowed before auto-submit">
              <Input name="max_tab_switches" type="number" min={0} max={50} required defaultValue={exam?.max_tab_switches ?? 3} />
            </Field>
          )}
        </fieldset>
      </div>

      <Button type="submit" disabled={busy}>
        {busy ? "Saving…" : exam ? "Save settings" : "Create test"}
      </Button>
    </form>
  );
}
