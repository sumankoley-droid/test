"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { Page } from "@/types/api";
import { QUESTION_TYPE_LABEL, formatMarks, type ExamDetail, type Question } from "@/types/exams";

/** Choose and order the test's questions from the bank (locked once the test opens). */
export function ExamQuestionsEditor({ exam }: { exam: ExamDetail }) {
  const router = useRouter();
  const [selected, setSelected] = useState<Question[]>(exam.questions);
  const [bank, setBank] = useState<Question[]>([]);
  const [search, setSearch] = useState("");
  const [subject, setSubject] = useState(exam.subject);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (!exam.editable) return;
    const query = new URLSearchParams({ page_size: "100" });
    if (subject.trim()) query.set("subject", subject.trim());
    if (search.trim()) query.set("q", search.trim());
    const timer = setTimeout(() => {
      api<Page<Question>>(`/questions?${query}`)
        .then((page) => setBank(page.items))
        .catch((err) => setError(errorMessage(err)));
    }, 300);
    return () => clearTimeout(timer);
  }, [exam.editable, search, subject]);

  const total = selected.reduce((sum, q) => sum + Number(q.marks), 0);
  const chosen = new Set(selected.map((q) => q.id));

  function change(next: Question[]) {
    setSelected(next);
    setDirty(true);
  }

  function move(index: number, by: number) {
    const next = [...selected];
    const [item] = next.splice(index, 1);
    next.splice(index + by, 0, item);
    change(next);
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api(`/exams/${exam.id}/questions`, { method: "PUT", json: { question_ids: selected.map((q) => q.id) } });
      setDirty(false);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-600">
          {selected.length} question{selected.length === 1 ? "" : "s"} · total {formatMarks(total)} marks
        </p>
        {exam.editable && (
          <Button onClick={save} disabled={busy || !dirty}>
            {busy ? "Saving…" : "Save questions"}
          </Button>
        )}
      </div>
      {!exam.editable && <Alert tone="info">Questions are locked because the test has opened.</Alert>}

      <ol className="space-y-2">
        {selected.map((question, index) => (
          <li key={question.id} className="flex items-start gap-3 rounded-lg border border-slate-200 bg-white p-3 text-sm">
            <span className="w-6 font-medium text-slate-500">{index + 1}.</span>
            <div className="min-w-0 flex-1">
              <p className="line-clamp-2 whitespace-pre-line">{question.text}</p>
              <p className="text-xs text-slate-500">
                {QUESTION_TYPE_LABEL[question.type]} · {formatMarks(question.marks)} marks
              </p>
            </div>
            {exam.editable && (
              <div className="flex shrink-0 gap-1">
                <Button variant="ghost" disabled={index === 0} onClick={() => move(index, -1)} aria-label="Move up">
                  ↑
                </Button>
                <Button
                  variant="ghost"
                  disabled={index === selected.length - 1}
                  onClick={() => move(index, 1)}
                  aria-label="Move down"
                >
                  ↓
                </Button>
                <Button variant="ghost" onClick={() => change(selected.filter((q) => q.id !== question.id))}>
                  Remove
                </Button>
              </div>
            )}
          </li>
        ))}
      </ol>

      {exam.editable && (
        <div className="space-y-3 rounded-lg border border-dashed border-slate-300 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-medium">Add from your question bank</h3>
            <Link href="/teacher/question-bank" className="text-sm text-brand-700 hover:underline">
              Open the question bank
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <Input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Subject" aria-label="Subject" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search question text" aria-label="Search" />
          </div>
          <ul className="max-h-80 space-y-1 overflow-y-auto">
            {bank.filter((q) => !chosen.has(q.id)).length === 0 && (
              <li className="text-sm text-slate-500">No more questions match.</li>
            )}
            {bank
              .filter((q) => !chosen.has(q.id))
              .map((question) => (
                <li key={question.id} className="flex items-center gap-3 rounded-lg px-2 py-1.5 text-sm hover:bg-slate-50">
                  <div className="min-w-0 flex-1">
                    <p className="truncate">{question.text}</p>
                    <p className="text-xs text-slate-500">
                      {QUESTION_TYPE_LABEL[question.type]} · {question.chapter ?? question.subject} ·{" "}
                      {formatMarks(question.marks)} marks
                    </p>
                  </div>
                  <Button variant="secondary" onClick={() => change([...selected, question])}>
                    Add
                  </Button>
                </li>
              ))}
          </ul>
        </div>
      )}
    </div>
  );
}
