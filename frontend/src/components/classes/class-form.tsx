"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { WEEKDAYS } from "@/lib/constants";
import { fromDateTimeLocal } from "@/lib/format";
import type { Audience, Batch, TeacherStudent, Weekday } from "@/types/api";
import type { ClassPlatform, ClassSummary } from "@/types/classes";

import { AudiencePicker } from "./audience-picker";
import { PLATFORM_LABEL } from "./labels";

const DAY_KEYS: Weekday[] = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const DURATIONS = [30, 45, 60, 90, 120, 180];

/** Schedule a class or a recurring series (Section 14.3). */
export function ClassForm({
  subjects,
  students,
  batches,
}: {
  subjects: string[];
  students: TeacherStudent[];
  batches: Batch[];
}) {
  const router = useRouter();
  const [platform, setPlatform] = useState<ClassPlatform>("google_meet");
  const [autoLink, setAutoLink] = useState(false);
  const [repeat, setRepeat] = useState(false);
  const [weekdays, setWeekdays] = useState<Weekday[]>([]);
  const [audience, setAudience] = useState<Audience>({ all_students: false, student_ids: [], batch_ids: [] });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function onStartChange(value: string) {
    // Default the series to the weekday of the first class.
    if (value && weekdays.length === 0) setWeekdays([DAY_KEYS[new Date(value).getDay()]]);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim() || null;
    if (repeat && weekdays.length === 0) {
      setError("Choose at least one weekday for the series.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api<ClassSummary[]>("/classes", {
        method: "POST",
        json: {
          title: text("title"),
          topic: text("topic"),
          subject: text("subject"),
          starts_at: fromDateTimeLocal(String(form.get("starts_at"))),
          duration_minutes: Number(form.get("duration_minutes")),
          platform,
          auto_create_link: autoLink,
          meeting_url: autoLink ? null : text("meeting_url"),
          meeting_id: autoLink ? null : text("meeting_id"),
          passcode: autoLink ? null : text("passcode"),
          audience,
          notes: text("notes"),
          repeat: repeat
            ? { weekdays, until: String(form.get("until")), link_per_class: form.get("link_per_class") === "on" }
            : null,
        },
      });
      router.push(created.length === 1 ? `/teacher/classes/${created[0].id}` : "/teacher/classes");
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-6">
      {error && <Alert>{error}</Alert>}
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Class</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Title">
            <Input name="title" required minLength={2} maxLength={200} placeholder="e.g. Quadratic equations" />
          </Field>
          <Field label="Topic (optional)">
            <Input name="topic" maxLength={255} />
          </Field>
          <Field label="Subject">
            <Input name="subject" required maxLength={100} list="teacher-subjects" defaultValue={subjects[0] ?? ""} />
            <datalist id="teacher-subjects">
              {subjects.map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
          </Field>
          <Field label="Date and start time">
            <Input name="starts_at" type="datetime-local" required onChange={(e) => onStartChange(e.target.value)} />
          </Field>
          <Field label="Duration">
            <Select name="duration_minutes" defaultValue="60">
              {DURATIONS.map((m) => (
                <option key={m} value={m}>
                  {m >= 60 ? `${m / 60} hour${m > 60 ? "s" : ""}` : `${m} minutes`}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label="Notes for students (optional)">
          <Textarea name="notes" maxLength={5000} placeholder="What to prepare, what to bring…" />
        </Field>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Meeting link</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Platform">
            <Select value={platform} onChange={(e) => setPlatform(e.target.value as ClassPlatform)}>
              {(Object.keys(PLATFORM_LABEL) as ClassPlatform[]).map((p) => (
                <option key={p} value={p}>
                  {PLATFORM_LABEL[p]}
                </option>
              ))}
            </Select>
          </Field>
          <fieldset className="space-y-1">
            <legend className="text-sm font-medium text-slate-700">Link</legend>
            <label className="flex items-center gap-2 text-sm">
              <input type="radio" checked={!autoLink} onChange={() => setAutoLink(false)} />
              I will paste the link
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="radio" checked={autoLink} onChange={() => setAutoLink(true)} />
              Create it automatically (needs Meet or Zoom connected)
            </label>
          </fieldset>
        </div>
        {!autoLink && (
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-3">
              <Field
                label={`${PLATFORM_LABEL[platform]} link`}
                hint={platform === "zoom" ? "https://…zoom.us/j/…" : "https://meet.google.com/abc-defg-hij"}
              >
                <Input name="meeting_url" type="url" required maxLength={500} />
              </Field>
            </div>
            <Field label="Meeting ID (optional)">
              <Input name="meeting_id" maxLength={50} />
            </Field>
            <Field label="Passcode (optional)">
              <Input name="passcode" maxLength={50} />
            </Field>
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <label className="flex items-center gap-2 text-lg font-semibold">
          <input type="checkbox" checked={repeat} onChange={(e) => setRepeat(e.target.checked)} />
          Repeat every week
        </label>
        {repeat && (
          <div className="space-y-4">
            <fieldset>
              <legend className="text-sm font-medium text-slate-700">On these days, at the same time</legend>
              <div className="mt-2 flex flex-wrap gap-2">
                {WEEKDAYS.map(({ value, label }) => (
                  <label
                    key={value}
                    className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm ${
                      weekdays.includes(value) ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300"
                    }`}
                  >
                    <input
                      type="checkbox"
                      className="sr-only"
                      checked={weekdays.includes(value)}
                      onChange={() =>
                        setWeekdays((current) =>
                          current.includes(value) ? current.filter((d) => d !== value) : [...current, value],
                        )
                      }
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Until (last date)" hint="Up to one year, at most 100 classes">
                <Input name="until" type="date" required />
              </Field>
              {autoLink && (
                <label className="flex items-center gap-2 self-end pb-2 text-sm">
                  <input type="checkbox" name="link_per_class" />
                  A separate link for each class
                </label>
              )}
            </div>
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Invite</h2>
        <AudiencePicker students={students} batches={batches} value={audience} onChange={setAudience} />
      </Card>

      <Button type="submit" disabled={busy}>
        {busy ? "Scheduling…" : repeat ? "Schedule the series" : "Schedule class"}
      </Button>
    </form>
  );
}
