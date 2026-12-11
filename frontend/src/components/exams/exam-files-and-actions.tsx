"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import type { ExamDetail } from "@/types/exams";

/** Optional question-paper PDF for written exams (6.1). */
export function QuestionPaper({ exam }: { exam: ExamDetail }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  return (
    <div className="space-y-3 text-sm">
      {error && <Alert>{error}</Alert>}
      {exam.has_question_paper ? (
        <p>
          <a href={`/api/v1/exams/${exam.id}/question-paper`} target="_blank" rel="noreferrer" className="text-brand-700 underline">
            {exam.question_paper_name ?? "Question paper"}
          </a>{" "}
          <span className="text-slate-500">(students can open it once the test opens)</span>
        </p>
      ) : (
        <p className="text-slate-600">No question paper. Add a PDF if the test is written on paper.</p>
      )}
      {exam.editable && (
        <div className="flex flex-wrap items-center gap-3">
          <label className="cursor-pointer text-brand-700 hover:underline">
            {exam.has_question_paper ? "Replace PDF" : "Upload PDF"}
            <input
              type="file"
              accept="application/pdf"
              className="sr-only"
              disabled={busy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                const body = new FormData();
                body.append("file", file);
                void run(() => api(`/exams/${exam.id}/question-paper`, { method: "POST", body }));
              }}
            />
          </label>
          {exam.has_question_paper && (
            <Button variant="ghost" disabled={busy} onClick={() => run(() => api(`/exams/${exam.id}/question-paper`, { method: "DELETE" }))}>
              Remove
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

export function PublishResultsButton({ examId }: { examId: number }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="space-y-2">
      {error && <Alert>{error}</Alert>}
      <Button
        disabled={busy}
        onClick={async () => {
          if (!window.confirm("Publish results? Students and parents are notified, and marks can no longer change.")) return;
          setBusy(true);
          setError(null);
          try {
            await api(`/exams/${examId}/publish-results`, { method: "POST" });
            router.refresh();
          } catch (err) {
            setError(errorMessage(err));
          } finally {
            setBusy(false);
          }
        }}
      >
        Publish results
      </Button>
    </div>
  );
}

export function DeleteTestButton({ examId }: { examId: number }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="space-y-2">
      {error && <Alert>{error}</Alert>}
      <Button
        variant="danger"
        onClick={async () => {
          if (!window.confirm("Delete this test? Assigned students are told it was cancelled.")) return;
          try {
            await api(`/exams/${examId}`, { method: "DELETE" });
            router.push("/teacher/tests");
            router.refresh();
          } catch (err) {
            setError(errorMessage(err));
          }
        }}
      >
        Delete test
      </Button>
    </div>
  );
}
