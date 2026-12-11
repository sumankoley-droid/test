"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate, fromDateTimeLocal, toDateTimeLocal } from "@/lib/format";
import type { Audience, Batch, TeacherStudent } from "@/types/api";
import type { ClassDetail, ClassPlatform } from "@/types/classes";

import { AudiencePicker } from "./audience-picker";
import { PLATFORM_LABEL } from "./labels";

/** A form section that saves through the API and refreshes the page. */
function useAction() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function run(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      await action();
      setDone(success);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  const messages = (
    <>
      {error && <Alert>{error}</Alert>}
      {done && <Alert tone="success">{done}</Alert>}
    </>
  );
  return { run, busy, messages };
}

function Section({ title, children, open = false }: { title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <summary className="cursor-pointer text-lg font-semibold">{title}</summary>
      <div className="mt-4 space-y-4">{children}</div>
    </details>
  );
}

/** Everything a teacher can change on a class page (Sections 14.3–14.7). */
export function ClassManagePanel({
  cls,
  students,
  batches,
}: {
  cls: ClassDetail;
  students: TeacherStudent[];
  batches: Batch[];
}) {
  const started = cls.status === "live" || cls.status === "completed";
  return (
    <div className="space-y-4">
      {cls.can_edit && <EditDetails cls={cls} />}
      {cls.can_edit && <Reschedule cls={cls} />}
      {cls.can_edit && <Invitees cls={cls} students={students} batches={batches} />}
      {started && <Recording cls={cls} />}
      {cls.status !== "cancelled" && <Materials cls={cls} />}
      {cls.can_edit && <Cancel cls={cls} />}
    </div>
  );
}

function EditDetails({ cls }: { cls: ClassDetail }) {
  const { run, busy, messages } = useAction();
  const [platform, setPlatform] = useState<ClassPlatform>(cls.platform);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim() || null;
    void run(
      () =>
        api(`/classes/${cls.id}`, {
          method: "PUT",
          json: {
            title: text("title"),
            topic: text("topic"),
            subject: text("subject"),
            platform,
            meeting_url: text("meeting_url"),
            meeting_id: text("meeting_id"),
            passcode: text("passcode"),
            notes: text("notes"),
          },
        }),
      "Class details saved.",
    );
  }

  return (
    <Section title="Edit details">
      <form onSubmit={onSubmit} className="space-y-4">
        {messages}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Title">
            <Input name="title" required minLength={2} maxLength={200} defaultValue={cls.title} />
          </Field>
          <Field label="Topic">
            <Input name="topic" maxLength={255} defaultValue={cls.topic ?? ""} />
          </Field>
          <Field label="Subject">
            <Input name="subject" required maxLength={100} defaultValue={cls.subject} />
          </Field>
          <Field label="Platform">
            <Select value={platform} onChange={(e) => setPlatform(e.target.value as ClassPlatform)}>
              {(Object.keys(PLATFORM_LABEL) as ClassPlatform[]).map((p) => (
                <option key={p} value={p}>
                  {PLATFORM_LABEL[p]}
                </option>
              ))}
            </Select>
          </Field>
          <div className="sm:col-span-2">
            <Field label="Meeting link">
              <Input name="meeting_url" type="url" required maxLength={500} defaultValue={cls.meeting_url ?? ""} />
            </Field>
          </div>
          <Field label="Meeting ID">
            <Input name="meeting_id" maxLength={50} defaultValue={cls.meeting_id ?? ""} />
          </Field>
          <Field label="Passcode">
            <Input name="passcode" maxLength={50} defaultValue={cls.passcode ?? ""} />
          </Field>
        </div>
        <Field label="Notes for students">
          <Textarea name="notes" maxLength={5000} defaultValue={cls.notes ?? ""} />
        </Field>
        <Button type="submit" disabled={busy}>
          Save details
        </Button>
      </form>
    </Section>
  );
}

function Reschedule({ cls }: { cls: ClassDetail }) {
  const { run, busy, messages } = useAction();

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(
      () =>
        api(`/classes/${cls.id}/reschedule`, {
          method: "POST",
          json: {
            starts_at: fromDateTimeLocal(String(form.get("starts_at"))),
            duration_minutes: Number(form.get("duration_minutes")),
          },
        }),
      "Class rescheduled. Invited students have been told.",
    );
  }

  return (
    <Section title="Reschedule">
      <form onSubmit={onSubmit} className="space-y-4">
        {messages}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="New date and start time">
            <Input name="starts_at" type="datetime-local" required defaultValue={toDateTimeLocal(cls.starts_at)} />
          </Field>
          <Field label="Duration (minutes)">
            <Input name="duration_minutes" type="number" min={15} max={480} required defaultValue={cls.duration_minutes} />
          </Field>
        </div>
        <Button type="submit" disabled={busy}>
          Reschedule
        </Button>
      </form>
    </Section>
  );
}

function Invitees({ cls, students, batches }: { cls: ClassDetail; students: TeacherStudent[]; batches: Batch[] }) {
  const { run, busy, messages } = useAction();
  const [audience, setAudience] = useState<Audience>({
    all_students: false,
    student_ids: cls.invitees.map((i) => i.id),
    batch_ids: [],
  });
  return (
    <Section title={`Invited students (${cls.invitees.length})`}>
      {messages}
      <AudiencePicker students={students} batches={batches} value={audience} onChange={setAudience} />
      <Button
        disabled={busy}
        onClick={() => run(() => api(`/classes/${cls.id}/invitees`, { method: "PUT", json: audience }), "Invitations updated.")}
      >
        Save invitations
      </Button>
    </Section>
  );
}

function Recording({ cls }: { cls: ClassDetail }) {
  const { run, busy, messages } = useAction();
  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const url = String(new FormData(event.currentTarget).get("recording_url") ?? "");
    void run(
      () => api(`/classes/${cls.id}/recording`, { method: "PUT", json: { recording_url: url } }),
      "Recording shared with the invited students.",
    );
  }
  return (
    <Section title="Recording" open={!cls.recording_url}>
      <form onSubmit={onSubmit} className="space-y-4">
        {messages}
        <Field label="Recording link" hint="Google Drive, Zoom cloud recording or YouTube">
          <Input name="recording_url" type="url" required maxLength={500} defaultValue={cls.recording_url ?? ""} />
        </Field>
        <Button type="submit" disabled={busy}>
          {cls.recording_url ? "Update recording" : "Share recording"}
        </Button>
      </form>
    </Section>
  );
}

function Materials({ cls }: { cls: ClassDetail }) {
  const { run, busy, messages } = useAction();

  function addLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    void run(async () => {
      await api(`/classes/${cls.id}/materials/link`, {
        method: "POST",
        json: { title: form.get("title"), url: form.get("url") },
      });
      formElement.reset();
    }, "Link added.");
  }

  function addFile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const body = new FormData(formElement);
    void run(async () => {
      await api(`/classes/${cls.id}/materials/file`, { method: "POST", body });
      formElement.reset();
    }, "File uploaded.");
  }

  return (
    <Section title={`Study material (${cls.materials.length})`}>
      {messages}
      {cls.materials.length > 0 && (
        <ul className="divide-y divide-slate-100 text-sm">
          {cls.materials.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2 py-2">
              <a
                href={m.has_file ? `/api/v1/classes/${cls.id}/materials/${m.id}/file` : (m.url ?? "#")}
                target="_blank"
                rel="noopener noreferrer"
                className="text-brand-700 hover:underline"
              >
                {m.title}
              </a>
              <span className="flex items-center gap-3 text-xs text-slate-500">
                {formatDate(m.created_at)}
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() =>
                    window.confirm(`Remove "${m.title}"?`) &&
                    run(() => api(`/classes/${cls.id}/materials/${m.id}`, { method: "DELETE" }), "Removed.")
                  }
                >
                  Remove
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={addLink} className="grid items-end gap-3 sm:grid-cols-[1fr_2fr_auto]">
        <Field label="Title">
          <Input name="title" required maxLength={200} />
        </Field>
        <Field label="Link">
          <Input name="url" type="url" required maxLength={500} placeholder="https://" />
        </Field>
        <Button type="submit" disabled={busy}>
          Add link
        </Button>
      </form>
      <form onSubmit={addFile} className="grid items-end gap-3 sm:grid-cols-[1fr_2fr_auto]">
        <Field label="Title">
          <Input name="title" required maxLength={200} />
        </Field>
        <Field label="File" hint="PDF, PNG or JPEG, up to 5 MB">
          <Input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg" required />
        </Field>
        <Button type="submit" disabled={busy}>
          Upload
        </Button>
      </form>
    </Section>
  );
}

function Cancel({ cls }: { cls: ClassDetail }) {
  const { run, busy, messages } = useAction();
  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const wholeSeries = form.get("whole_series") === "on";
    const question = wholeSeries ? "Cancel this class and the rest of the series?" : "Cancel this class?";
    if (!window.confirm(question)) return;
    void run(
      () =>
        api(`/classes/${cls.id}/cancel`, {
          method: "POST",
          json: { reason: String(form.get("reason") ?? "").trim(), whole_series: wholeSeries },
        }),
      "Cancelled. Invited students have been told.",
    );
  }
  return (
    <Card className="space-y-3 border-red-200">
      <h2 className="text-lg font-semibold text-red-800">Cancel class</h2>
      <form onSubmit={onSubmit} className="space-y-3">
        {messages}
        <Field label="Reason (students will see it)">
          <Textarea name="reason" required minLength={3} maxLength={255} rows={2} />
        </Field>
        {cls.series_id && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="whole_series" />
            Also cancel the later classes of this series
          </label>
        )}
        <Button type="submit" variant="danger" disabled={busy}>
          Cancel class
        </Button>
      </form>
    </Card>
  );
}
