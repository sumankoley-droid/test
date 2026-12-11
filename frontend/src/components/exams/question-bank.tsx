"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { QUESTION_TYPE_LABEL, formatMarks, type Question } from "@/types/exams";

import { QuestionForm } from "./question-form";

export function QuestionBank({ questions, defaultSubject }: { questions: Question[]; defaultSubject?: string }) {
  const [adding, setAdding] = useState(false);

  return (
    <div className="space-y-4">
      {adding ? (
        <Card>
          <h2 className="mb-4 font-semibold">New question</h2>
          <QuestionForm defaultSubject={defaultSubject} onDone={() => setAdding(false)} />
        </Card>
      ) : (
        <Button onClick={() => setAdding(true)}>New question</Button>
      )}
      {questions.length === 0 ? (
        <EmptyState title="No questions here yet">Add one, or upload many from Excel or CSV.</EmptyState>
      ) : (
        <ul className="space-y-3">
          {questions.map((question) => (
            <li key={question.id}>
              <QuestionCard question={question} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function QuestionCard({ question }: { question: Question }) {
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [imageVersion, setImageVersion] = useState(0);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function uploadImage(file: File) {
    const body = new FormData();
    body.append("file", file);
    await run(() => api(`/questions/${question.id}/image`, { method: "POST", body }));
    setImageVersion((v) => v + 1);
  }

  if (editing) {
    return (
      <Card>
        <h2 className="mb-4 font-semibold">Edit question</h2>
        <QuestionForm question={question} onDone={() => setEditing(false)} />
      </Card>
    );
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2 text-xs text-slate-500">
        <span>
          {QUESTION_TYPE_LABEL[question.type]} · {question.subject}
          {question.chapter ? ` · ${question.chapter}` : ""} · {formatMarks(question.marks)} marks
        </span>
        <span>
          {question.used_in_tests > 0 && `In ${question.used_in_tests} test${question.used_in_tests === 1 ? "" : "s"}`}
          {question.locked && " · locked (a test using it has opened)"}
        </span>
      </div>
      <p className="whitespace-pre-line">{question.text}</p>
      {question.has_image && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`/api/v1/questions/${question.id}/image?v=${imageVersion}`}
          alt="Question figure"
          className="max-h-48 rounded border border-slate-200"
        />
      )}
      {question.options.length > 0 && (
        <ul className="space-y-1 text-sm">
          {question.options.map((option, index) => (
            <li key={option.id} className={option.is_correct ? "font-medium text-emerald-700" : "text-slate-700"}>
              {String.fromCharCode(65 + index)}. {option.text} {option.is_correct && "✓"}
            </li>
          ))}
        </ul>
      )}
      {question.accepted_answers.length > 0 && (
        <p className="text-sm text-emerald-700">Accepted: {question.accepted_answers.join(", ")}</p>
      )}
      {question.explanation && <p className="text-sm text-slate-600">Explanation: {question.explanation}</p>}
      {error && <Alert>{error}</Alert>}
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="secondary" disabled={busy || question.locked} onClick={() => setEditing(true)}>
          Edit
        </Button>
        <Button variant="secondary" disabled={busy} onClick={() => run(() => api(`/questions/${question.id}/duplicate`, { method: "POST" }))}>
          Duplicate
        </Button>
        {!question.locked && (
          <label className="cursor-pointer text-sm text-brand-700 hover:underline">
            {question.has_image ? "Replace image" : "Add image"}
            <input
              type="file"
              accept="image/png,image/jpeg"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void uploadImage(file);
                e.target.value = "";
              }}
            />
          </label>
        )}
        {question.has_image && !question.locked && (
          <Button variant="ghost" disabled={busy} onClick={() => run(() => api(`/questions/${question.id}/image`, { method: "DELETE" }))}>
            Remove image
          </Button>
        )}
        <Button
          variant="ghost"
          className="ml-auto text-red-700"
          disabled={busy}
          onClick={() => {
            const note = question.used_in_tests ? " Tests that use it keep it." : "";
            if (window.confirm(`Delete this question from your bank?${note}`)) {
              void run(() => api(`/questions/${question.id}`, { method: "DELETE" }));
            }
          }}
        >
          Delete
        </Button>
      </div>
    </Card>
  );
}
