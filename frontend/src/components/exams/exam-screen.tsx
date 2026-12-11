"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/field";
import { ApiError, api, errorMessage } from "@/lib/api/client";
import {
  formatMarks,
  type AnswerState,
  type AttemptQuestion,
  type AttemptState,
  type QuestionType,
  type TabSwitchResult,
} from "@/types/exams";

type SaveState = "idle" | "saving" | "saved" | "error";
type AnswerPatch = { selected_option_ids?: number[]; text_answer?: string; marked_for_review?: boolean };

const HINT: Record<QuestionType, string> = {
  mcq_single: "Choose one answer",
  mcq_multiple: "Choose every correct answer",
  true_false: "True or false",
  fill_blank: "Type the missing word or words",
  short_answer: "Write a short answer",
  long_answer: "Write your answer",
  file_upload: "Upload a photo or PDF of your written work",
};

function clock(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = String(Math.floor((seconds % 3600) / 60)).padStart(2, "0");
  const s = String(seconds % 60).padStart(2, "0");
  return h > 0 ? `${h}:${m}:${s}` : `${m}:${s}`;
}

function isAnswered(question: AttemptQuestion, answer: AnswerState | undefined): boolean {
  if (!answer) return false;
  if (question.type === "mcq_single" || question.type === "mcq_multiple" || question.type === "true_false") {
    return answer.selected_option_ids.length > 0;
  }
  if (question.type === "file_upload") return Boolean(answer.file_name);
  return Boolean(answer.text_answer?.trim());
}

function emptyAnswer(questionId: number): AnswerState {
  return { question_id: questionId, selected_option_ids: [], text_answer: null, file_name: null, marked_for_review: false };
}

/**
 * The exam screen (Section 6.2). The server owns the timer and every answer is saved as it
 * changes, so a refresh or a lost connection loses nothing. Copying and the context menu are
 * disabled, and leaving the tab is reported to the server.
 */
export function ExamScreen({ initial }: { initial: AttemptState }) {
  const router = useRouter();
  const attemptId = initial.attempt_id;
  const resultPath = `/student/tests/${initial.exam_id}/result`;
  const questions = initial.questions;

  const [answers, setAnswers] = useState<Record<number, AnswerState>>(() =>
    Object.fromEntries(initial.answers.map((a) => [a.question_id, a])),
  );
  const [index, setIndex] = useState(0);
  const [remaining, setRemaining] = useState(initial.remaining_seconds);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [tabWarning, setTabWarning] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const finished = useRef(false);
  const submittingRef = useRef(false);
  const pendingText = useRef<{ questionId: number; text: string } | null>(null);
  const textTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const finish = useCallback(() => {
    if (finished.current) return;
    finished.current = true;
    router.replace(resultPath);
    router.refresh();
  }, [router, resultPath]);

  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && (err.code === "time_up" || err.code === "attempt_closed")) {
        finish();
        return;
      }
      setSaveState("error");
      setError(errorMessage(err));
    },
    [finish],
  );

  const save = useCallback(
    async (questionId: number, patch: AnswerPatch) => {
      if (finished.current) return;
      setSaveState("saving");
      try {
        // The screen's own state is the source of truth while typing; the reply only confirms.
        await api<AnswerState>(`/exams/attempts/${attemptId}/answers/${questionId}`, { method: "PUT", json: patch });
        setSaveState("saved");
        setError(null);
      } catch (err) {
        handleError(err);
      }
    },
    [attemptId, handleError],
  );

  const flushText = useCallback(async () => {
    if (textTimer.current) {
      clearTimeout(textTimer.current);
      textTimer.current = null;
    }
    const pending = pendingText.current;
    pendingText.current = null;
    if (pending) await save(pending.questionId, { text_answer: pending.text });
  }, [save]);

  const submit = useCallback(async () => {
    if (finished.current || submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    await flushText();
    try {
      await api(`/exams/attempts/${attemptId}/submit`, { method: "POST" });
    } catch (err) {
      if (!(err instanceof ApiError && err.code === "attempt_closed")) {
        submittingRef.current = false;
        setSubmitting(false);
        setError(errorMessage(err));
        return;
      }
    }
    finish();
  }, [attemptId, finish, flushText]);

  // The countdown follows the server's deadline, corrected for the browser clock's offset.
  const submitRef = useRef(submit);
  useEffect(() => {
    submitRef.current = submit;
  }, [submit]);
  useEffect(() => {
    if (initial.status !== "in_progress") {
      finish();
      return;
    }
    const offset = Date.parse(initial.server_now) - Date.now();
    const deadline = Date.parse(initial.deadline_at);
    const tick = () => {
      const left = Math.max(0, Math.round((deadline - (Date.now() + offset)) / 1000));
      setRemaining(left);
      if (left === 0) void submitRef.current();
    };
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [finish, initial.deadline_at, initial.server_now, initial.status]);

  // Leaving the tab is counted on the server; past the test's limit it submits the attempt.
  useEffect(() => {
    function onVisibilityChange() {
      if (document.visibilityState !== "hidden" || finished.current) return;
      void flushText();
      api<TabSwitchResult>(`/exams/attempts/${attemptId}/tab-switch`, { method: "POST" })
        .then((result) => {
          if (result.submitted) {
            finish();
          } else if (result.max_tab_switches !== null) {
            setTabWarning(
              `You left the test ${result.tab_switch_count} time${result.tab_switch_count === 1 ? "" : "s"}. ` +
                `After ${result.max_tab_switches}, it is submitted automatically.`,
            );
          }
        })
        .catch(() => undefined);
    }
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => document.removeEventListener("visibilitychange", onVisibilityChange);
  }, [attemptId, finish, flushText]);

  function setLocal(questionId: number, patch: Partial<AnswerState>) {
    setAnswers((current) => ({ ...current, [questionId]: { ...(current[questionId] ?? emptyAnswer(questionId)), ...patch } }));
  }

  function choose(question: AttemptQuestion, optionId: number) {
    const current = answers[question.id]?.selected_option_ids ?? [];
    const next =
      question.type === "mcq_multiple"
        ? current.includes(optionId)
          ? current.filter((id) => id !== optionId)
          : [...current, optionId]
        : [optionId];
    setLocal(question.id, { selected_option_ids: next });
    void save(question.id, { selected_option_ids: next });
  }

  function clearChoice(question: AttemptQuestion) {
    setLocal(question.id, { selected_option_ids: [] });
    void save(question.id, { selected_option_ids: [] });
  }

  function typeText(questionId: number, text: string) {
    setLocal(questionId, { text_answer: text });
    if (pendingText.current && pendingText.current.questionId !== questionId) void flushText();
    pendingText.current = { questionId, text };
    if (textTimer.current) clearTimeout(textTimer.current);
    textTimer.current = setTimeout(() => void flushText(), 800);
  }

  function toggleReview(question: AttemptQuestion) {
    const flag = !(answers[question.id]?.marked_for_review ?? false);
    setLocal(question.id, { marked_for_review: flag });
    void save(question.id, { marked_for_review: flag });
  }

  async function upload(question: AttemptQuestion, file: File) {
    const body = new FormData();
    body.append("file", file);
    setSaveState("saving");
    try {
      const saved = await api<AnswerState>(`/exams/attempts/${attemptId}/answers/${question.id}/file`, { method: "POST", body });
      setLocal(question.id, { file_name: saved.file_name });
      setSaveState("saved");
      setError(null);
    } catch (err) {
      handleError(err);
    }
  }

  function go(to: number) {
    void flushText();
    setIndex(Math.max(0, Math.min(questions.length - 1, to)));
  }

  if (questions.length === 0) return <Alert>This test has no questions.</Alert>;

  const question = questions[index];
  const answer = answers[question.id];
  const answered = questions.filter((q) => isAnswered(q, answers[q.id])).length;
  const marked = questions.filter((q) => answers[q.id]?.marked_for_review).length;
  const choiceType = question.type === "mcq_multiple" ? "checkbox" : "radio";

  return (
    <div
      className="space-y-4 select-none"
      onCopy={(e) => e.preventDefault()}
      onCut={(e) => e.preventDefault()}
      onContextMenu={(e) => e.preventDefault()}
    >
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/95 p-4 shadow-sm backdrop-blur">
        <div>
          <h1 className="font-semibold">{initial.exam_title}</h1>
          <p className="text-xs text-slate-500">
            {initial.subject} · attempt {initial.attempt_number}
          </p>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-xs text-slate-500" aria-live="polite">
            {saveState === "saving" ? "Saving…" : saveState === "saved" ? "All answers saved" : saveState === "error" ? "Not saved" : ""}
          </span>
          <span
            role="timer"
            aria-label="Time left"
            className={`rounded-lg px-3 py-1.5 font-mono text-lg font-semibold ${remaining <= 300 ? "bg-red-50 text-red-700" : "bg-slate-100"}`}
          >
            {clock(remaining)}
          </span>
        </div>
      </div>

      {tabWarning && <Alert tone="warning">{tabWarning}</Alert>}
      {error && <Alert>{error}</Alert>}

      <div className="grid gap-4 lg:grid-cols-[1fr_250px]">
        <Card className="space-y-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-semibold">
              Question {question.number} of {questions.length}
            </h2>
            <span className="text-sm text-slate-500">
              {formatMarks(question.marks)} mark{Number(question.marks) === 1 ? "" : "s"} · {HINT[question.type]}
            </span>
          </div>
          <p className="whitespace-pre-line text-base leading-relaxed">{question.text}</p>
          {question.has_image && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={`/api/v1/questions/${question.id}/image`}
              alt="Figure for this question"
              className="max-h-80 rounded border border-slate-200"
              draggable={false}
            />
          )}

          {question.options.length > 0 && (
            <div className="space-y-2">
              {question.options.map((option, i) => {
                const checked = answer?.selected_option_ids.includes(option.id) ?? false;
                return (
                  <label
                    key={option.id}
                    className={`flex cursor-pointer items-center gap-3 rounded-lg border px-4 py-3 ${
                      checked ? "border-brand-600 bg-brand-50" : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <input
                      type={choiceType}
                      name={`question-${question.id}`}
                      checked={checked}
                      onChange={() => choose(question, option.id)}
                    />
                    <span className="text-sm font-medium text-slate-500">{String.fromCharCode(65 + i)}</span>
                    <span>{option.text}</span>
                  </label>
                );
              })}
              {question.type !== "mcq_multiple" && (answer?.selected_option_ids.length ?? 0) > 0 && (
                <Button variant="ghost" onClick={() => clearChoice(question)}>
                  Clear answer
                </Button>
              )}
            </div>
          )}

          {question.type === "fill_blank" && (
            <Input
              className="select-text"
              value={answer?.text_answer ?? ""}
              maxLength={10000}
              onChange={(e) => typeText(question.id, e.target.value)}
              onBlur={() => void flushText()}
              placeholder="Your answer"
              aria-label="Your answer"
            />
          )}
          {(question.type === "short_answer" || question.type === "long_answer") && (
            <Textarea
              className="select-text"
              rows={question.type === "long_answer" ? 12 : 4}
              value={answer?.text_answer ?? ""}
              maxLength={10000}
              onChange={(e) => typeText(question.id, e.target.value)}
              onBlur={() => void flushText()}
              aria-label="Your answer"
            />
          )}
          {question.type === "file_upload" && (
            <div className="space-y-2 text-sm">
              {answer?.file_name && <p>Uploaded: {answer.file_name}</p>}
              <input
                type="file"
                accept="application/pdf,image/png,image/jpeg"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) void upload(question, file);
                }}
              />
            </div>
          )}

          <div className="flex flex-wrap justify-between gap-2 border-t border-slate-100 pt-4">
            <Button variant="secondary" disabled={index === 0} onClick={() => go(index - 1)}>
              Previous
            </Button>
            <Button variant="ghost" onClick={() => toggleReview(question)}>
              {answer?.marked_for_review ? "Unmark review" : "Mark for review"}
            </Button>
            <Button disabled={index === questions.length - 1} onClick={() => go(index + 1)}>
              Next
            </Button>
          </div>
        </Card>

        <aside className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold">Questions</h2>
            <div className="grid grid-cols-5 gap-2">
              {questions.map((q, i) => {
                const state = answers[q.id];
                const tone = state?.marked_for_review
                  ? "border-amber-300 bg-amber-100"
                  : isAnswered(q, state)
                    ? "border-emerald-300 bg-emerald-100"
                    : "border-slate-300 bg-white";
                return (
                  <button
                    key={q.id}
                    type="button"
                    onClick={() => go(i)}
                    aria-current={i === index ? "step" : undefined}
                    className={`h-9 rounded-md border text-sm ${tone} ${i === index ? "ring-2 ring-brand-600" : ""}`}
                  >
                    {q.number}
                  </button>
                );
              })}
            </div>
            <ul className="space-y-1 text-xs text-slate-600">
              <li>
                <span className="mr-2 inline-block size-3 rounded border border-emerald-300 bg-emerald-100" />
                Answered ({answered})
              </li>
              <li>
                <span className="mr-2 inline-block size-3 rounded border border-amber-300 bg-amber-100" />
                Marked for review ({marked})
              </li>
              <li>
                <span className="mr-2 inline-block size-3 rounded border border-slate-300 bg-white" />
                Not answered ({questions.length - answered})
              </li>
            </ul>
          </Card>
          <Button className="w-full" disabled={submitting} onClick={() => setConfirming(true)}>
            Submit test
          </Button>
        </aside>
      </div>

      {confirming && (
        <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/40 p-4" role="dialog" aria-modal="true">
          <Card className="w-full max-w-md space-y-4">
            <h2 className="text-lg font-semibold">Submit your test?</h2>
            <p className="text-sm text-slate-600">
              {answered} of {questions.length} answered
              {marked > 0 ? `, ${marked} marked for review` : ""}. You cannot change your answers after submitting.
            </p>
            <div className="flex gap-2">
              <Button disabled={submitting} onClick={() => void submit()}>
                {submitting ? "Submitting…" : "Submit"}
              </Button>
              <Button variant="secondary" disabled={submitting} onClick={() => setConfirming(false)}>
                Keep working
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
