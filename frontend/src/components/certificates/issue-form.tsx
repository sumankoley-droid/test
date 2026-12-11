"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { Page, TeacherStudent, User } from "@/types/api";
import { CERTIFICATE_TYPE_LABEL, type Certificate, type CertificateType } from "@/types/certificates";

type StudentOption = { id: number; label: string; bookingId?: number; bookingStatus?: string };

/** Manual issue (Section 15.5). Teachers pick from their students; the admin searches. */
export function IssueCertificateForm({ mode, students = [] }: { mode: "teacher" | "admin"; students?: TeacherStudent[] }) {
  const router = useRouter();
  const [type, setType] = useState<CertificateType>("participation");
  const [studentId, setStudentId] = useState<number | null>(null);
  const [options, setOptions] = useState<StudentOption[]>(
    students.map((s) => ({
      id: s.id,
      label: `${s.name} (${s.subject})`,
      bookingId: s.booking_id,
      bookingStatus: s.booking_status,
    })),
  );
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [issued, setIssued] = useState<Certificate | null>(null);
  const [busy, setBusy] = useState(false);

  const selected = options.find((o) => o.id === studentId);
  const isTest = type === "test_achievement" || type === "merit";

  async function searchStudents() {
    setError(null);
    try {
      const page = await api<Page<User>>(`/admin/students?q=${encodeURIComponent(query)}&page_size=20`);
      setOptions(page.items.map((u) => ({ id: u.id, label: `${u.name} (${u.email})` })));
      setStudentId(page.items[0]?.id ?? null);
      if (page.items.length === 0) setError("No students match that search.");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!studentId) {
      setError("Choose a student.");
      return;
    }
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim() || null;
    const number = (name: string) => (text(name) ? Number(text(name)) : null);
    const bookingId = mode === "teacher" && type === "course_completion" ? selected?.bookingId ?? null : number("booking_id");

    setBusy(true);
    setError(null);
    setIssued(null);
    try {
      const certificate = await api<Certificate>("/certificates", {
        method: "POST",
        json: {
          student_id: studentId,
          type,
          title: text("title"),
          booking_id: bookingId,
          exam_id: isTest ? number("exam_id") : null,
          score_text: isTest ? text("score_text") : null,
          grade: isTest ? text("grade") : null,
          rank: type === "merit" ? number("rank") : null,
          period_start: text("period_start"),
          period_end: text("period_end"),
        },
      });
      setIssued(certificate);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {issued && (
        <Alert tone="success">
          Issued {issued.number} to {issued.student_name}.
        </Alert>
      )}

      {mode === "admin" && (
        <div className="flex gap-2">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search students by name or email"
            aria-label="Search students"
          />
          <Button variant="secondary" onClick={searchStudents}>
            Search
          </Button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Student">
          <Select
            value={studentId ?? ""}
            onChange={(e) => setStudentId(e.target.value ? Number(e.target.value) : null)}
            required
          >
            <option value="">{options.length ? "Choose a student" : "No students yet"}</option>
            {options.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Certificate type">
          <Select value={type} onChange={(e) => setType(e.target.value as CertificateType)}>
            {(Object.keys(CERTIFICATE_TYPE_LABEL) as CertificateType[]).map((value) => (
              <option key={value} value={value}>
                {CERTIFICATE_TYPE_LABEL[value]}
              </option>
            ))}
          </Select>
        </Field>
        <Field
          label={type === "participation" ? "Workshop or class" : "Title (optional)"}
          hint={type === "participation" ? undefined : "Leave empty to use the tuition or test name"}
        >
          <Input name="title" maxLength={255} required={type === "participation"} />
        </Field>

        {type === "course_completion" && mode === "admin" && (
          <Field label="Booking ID" hint="The completed booking this certificate is for">
            <Input name="booking_id" type="number" min={1} required />
          </Field>
        )}
        {type === "course_completion" && mode === "teacher" && selected && selected.bookingStatus !== "completed" && (
          <Alert tone="info">Mark this student&apos;s tuition completed first. The certificate is then issued automatically.</Alert>
        )}

        {isTest && (
          <>
            <Field label="Test ID" hint="The number in the test's web address">
              <Input name="exam_id" type="number" min={1} required />
            </Field>
            <Field label="Score (optional)" hint="e.g. 45 / 50 (90%)">
              <Input name="score_text" maxLength={100} />
            </Field>
            <Field label="Grade (optional)">
              <Input name="grade" maxLength={10} />
            </Field>
          </>
        )}
        {type === "merit" && (
          <Field label="Rank">
            <Select name="rank" defaultValue="1">
              <option value="1">1st</option>
              <option value="2">2nd</option>
              <option value="3">3rd</option>
            </Select>
          </Field>
        )}
        {(type === "participation" || type === "course_completion") && (
          <>
            <Field label="From (optional)">
              <Input name="period_start" type="date" />
            </Field>
            <Field label="To (optional)">
              <Input name="period_end" type="date" />
            </Field>
          </>
        )}
      </div>
      <Button type="submit" disabled={busy}>
        {busy ? "Issuing…" : "Issue certificate"}
      </Button>
    </form>
  );
}
