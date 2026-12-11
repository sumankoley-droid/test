"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { MODE_LABEL, WEEKDAYS } from "@/lib/constants";
import type { Booking, LessonMode, TeacherPublic, Weekday } from "@/types/api";

function todayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

export function BookingForm({ tutor }: { tutor: TeacherPublic }) {
  const modes: LessonMode[] =
    tutor.mode === "online" || tutor.mode === "offline" ? [tutor.mode] : ["online", "offline"];
  const [days, setDays] = useState<Weekday[]>([]);
  const [minDate, setMinDate] = useState<string>();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  // Set after mount so the server and browser render the same HTML.
  useEffect(() => setMinDate(todayIso()), []);

  function toggleDay(day: Weekday) {
    setDays((current) => (current.includes(day) ? current.filter((d) => d !== day) : [...current, day]));
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (days.length === 0) {
      setError("Pick at least one preferred day.");
      return;
    }
    const form = new FormData(event.currentTarget);
    setSubmitting(true);
    setError(null);
    try {
      await api<Booking>("/bookings", {
        method: "POST",
        json: {
          teacher_id: tutor.id,
          subject: form.get("subject"),
          class_level: form.get("class_level"),
          mode: form.get("mode"),
          preferred_days: days,
          preferred_time: form.get("preferred_time"),
          start_date: form.get("start_date"),
          message: form.get("message") || null,
        },
      });
      setSent(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (sent) {
    return (
      <Alert tone="success">
        Request sent. {tutor.name} will accept or decline it, and you will be notified. Track it in{" "}
        <Link href="/student/bookings" className="font-medium underline">
          My bookings
        </Link>
        .
      </Alert>
    );
  }

  return (
    <form onSubmit={onSubmit} className="@container space-y-4">
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-4 @md:grid-cols-2">
        <Field label="Subject">
          <Select name="subject" required>
            {tutor.subjects.map((subject) => (
              <option key={subject}>{subject}</option>
            ))}
          </Select>
        </Field>
        <Field label="Class or board">
          <Input name="class_level" required maxLength={100} placeholder="e.g. Class 10 CBSE" />
        </Field>
        <Field label="Mode">
          <Select name="mode" required>
            {modes.map((mode) => (
              <option key={mode} value={mode}>
                {MODE_LABEL[mode]}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Preferred time">
          <Input name="preferred_time" required maxLength={50} placeholder="e.g. 5–6 PM" />
        </Field>
        <Field label="Start date">
          <Input name="start_date" type="date" required min={minDate} />
        </Field>
      </div>
      <fieldset>
        <legend className="text-sm font-medium text-slate-700">Preferred days</legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {WEEKDAYS.map(({ value, label }) => (
            <label
              key={value}
              className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm ${
                days.includes(value) ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300"
              }`}
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={days.includes(value)}
                onChange={() => toggleDay(value)}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <Field label="Message (optional)">
        <Textarea name="message" maxLength={1000} placeholder="What do you need help with?" />
      </Field>
      <Button type="submit" disabled={submitting} size="lg" className="w-full">
        {submitting ? "Sending…" : "Send booking request"}
      </Button>
    </form>
  );
}
