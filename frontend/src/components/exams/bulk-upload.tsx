"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button, buttonClass } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { QUESTION_TYPE_LABEL, type BulkPreview } from "@/types/exams";

/** Excel/CSV upload with a preview that shows every row's errors before saving (6.1). */
export function BulkUpload() {
  const [preview, setPreview] = useState<BulkPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<number | null>(null);

  async function check(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      setPreview(await api<BulkPreview>("/questions/bulk/preview", { method: "POST", body: new FormData(event.currentTarget) }));
    } catch (err) {
      setPreview(null);
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!preview) return;
    const questions = preview.rows.flatMap((row) => (row.question ? [row.question] : []));
    setBusy(true);
    setError(null);
    try {
      const result = await api<{ created: number }>("/questions/bulk", { method: "POST", json: { questions } });
      setSaved(result.created);
      setPreview(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <Card className="space-y-4">
        <p className="text-sm text-slate-600">
          Columns: Subject, Chapter, Question, Type, Option A–D, Correct Answer, Marks, Explanation. For MCQs
          the correct answer is the option letter (&quot;B&quot;, or &quot;A, C&quot; for several); for
          fill-in-the-blank, separate accepted answers with &quot;|&quot;.
        </p>
        <div className="flex flex-wrap gap-2">
          <a href="/api/v1/questions/bulk/template?format=xlsx" className={buttonClass("secondary")}>
            Download Excel template
          </a>
          <a href="/api/v1/questions/bulk/template?format=csv" className={buttonClass("secondary")}>
            Download CSV template
          </a>
        </div>
        <form onSubmit={check} className="grid items-end gap-3 sm:grid-cols-[1fr_200px_auto]">
          <Field label="File (.xlsx or .csv)">
            <Input name="file" type="file" accept=".xlsx,.csv" required />
          </Field>
          <Field label="Subject for rows without one">
            <Input name="default_subject" maxLength={100} />
          </Field>
          <Button type="submit" disabled={busy}>
            {busy ? "Checking…" : "Check file"}
          </Button>
        </form>
      </Card>

      {error && <Alert>{error}</Alert>}
      {saved !== null && (
        <Alert tone="success">
          {saved} question{saved === 1 ? "" : "s"} added.{" "}
          <Link href="/teacher/question-bank" className="font-medium underline">
            Open the question bank
          </Link>
        </Alert>
      )}

      {preview && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm">
              <span className="font-medium text-emerald-700">{preview.valid} ready</span>
              {preview.invalid > 0 && (
                <span className="font-medium text-red-700"> · {preview.invalid} with errors (they will be skipped)</span>
              )}
            </p>
            <Button onClick={save} disabled={busy || preview.valid === 0}>
              Save {preview.valid} question{preview.valid === 1 ? "" : "s"}
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
                <tr>
                  <th className="px-3 py-2">Row</th>
                  <th className="px-3 py-2">Question</th>
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Marks</th>
                  <th className="px-3 py-2">Check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview.rows.map((row) => (
                  <tr key={row.row} className={row.errors.length ? "bg-red-50" : undefined}>
                    <td className="px-3 py-2 text-slate-500">{row.row}</td>
                    <td className="max-w-md px-3 py-2">{row.values["Question"] || "—"}</td>
                    <td className="px-3 py-2">{row.question ? QUESTION_TYPE_LABEL[row.question.type] : row.values["Type"] || "—"}</td>
                    <td className="px-3 py-2">{row.values["Marks"] || "—"}</td>
                    <td className="px-3 py-2">
                      {row.errors.length === 0 ? (
                        <span className="text-emerald-700">OK</span>
                      ) : (
                        <ul className="list-disc pl-4 text-red-700">
                          {row.errors.map((e) => (
                            <li key={e}>{e}</li>
                          ))}
                        </ul>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
