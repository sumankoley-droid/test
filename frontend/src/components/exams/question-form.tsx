"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { QUESTION_TYPE_LABEL, type Question, type QuestionType, type QuestionWrite } from "@/types/exams";

type OptionDraft = { text: string; is_correct: boolean };

const EMPTY_OPTIONS: OptionDraft[] = [
  { text: "", is_correct: true },
  { text: "", is_correct: false },
  { text: "", is_correct: false },
  { text: "", is_correct: false },
];

function initialOptions(question?: Question): OptionDraft[] {
  if (question && (question.type === "mcq_single" || question.type === "mcq_multiple")) {
    return question.options.map((o) => ({ text: o.text, is_correct: o.is_correct }));
  }
  return EMPTY_OPTIONS.map((o) => ({ ...o }));
}

/** Add or edit one bank question (Section 6.1). */
export function QuestionForm({
  question,
  defaultSubject = "",
  onDone,
}: {
  question?: Question;
  defaultSubject?: string;
  onDone: (saved: Question | null) => void;
}) {
  const router = useRouter();
  const [type, setType] = useState<QuestionType>(question?.type ?? "mcq_single");
  const [options, setOptions] = useState<OptionDraft[]>(() => initialOptions(question));
  const [trueIsCorrect, setTrueIsCorrect] = useState(
    question?.type === "true_false" ? question.options.some((o) => o.text === "True" && o.is_correct) : true,
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function updateOption(index: number, patch: Partial<OptionDraft>) {
    setOptions((current) =>
      current.map((option, i) => {
        if (i === index) return { ...option, ...patch };
        // One correct answer only: choosing a new one clears the others.
        if (patch.is_correct && type === "mcq_single") return { ...option, is_correct: false };
        return option;
      }),
    );
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body: QuestionWrite = {
      subject: String(form.get("subject") ?? ""),
      chapter: String(form.get("chapter") ?? "") || null,
      type,
      text: String(form.get("text") ?? ""),
      marks: String(form.get("marks") ?? ""),
      explanation: String(form.get("explanation") ?? "") || null,
      options: [],
      accepted_answers: [],
    };
    if (type === "mcq_single" || type === "mcq_multiple") {
      body.options = options.filter((o) => o.text.trim());
    } else if (type === "true_false") {
      body.options = [
        { text: "True", is_correct: trueIsCorrect },
        { text: "False", is_correct: !trueIsCorrect },
      ];
    } else if (type === "fill_blank") {
      body.accepted_answers = String(form.get("accepted") ?? "")
        .split("\n")
        .map((a) => a.trim())
        .filter(Boolean);
    }
    setBusy(true);
    setError(null);
    try {
      const saved = await api<Question>(question ? `/questions/${question.id}` : "/questions", {
        method: question ? "PUT" : "POST",
        json: body,
      });
      router.refresh();
      onDone(saved);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  const choice = type === "mcq_single" || type === "mcq_multiple";

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-4 sm:grid-cols-4">
        <Field label="Type">
          <Select value={type} onChange={(e) => setType(e.target.value as QuestionType)}>
            {(Object.keys(QUESTION_TYPE_LABEL) as QuestionType[]).map((t) => (
              <option key={t} value={t}>
                {QUESTION_TYPE_LABEL[t]}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Subject">
          <Input name="subject" required maxLength={100} defaultValue={question?.subject ?? defaultSubject} />
        </Field>
        <Field label="Chapter (optional)">
          <Input name="chapter" maxLength={150} defaultValue={question?.chapter ?? ""} />
        </Field>
        <Field label="Marks">
          <Input name="marks" type="number" min={0.25} step={0.25} required defaultValue={question?.marks ?? "1"} />
        </Field>
      </div>
      <Field label="Question">
        <Textarea name="text" rows={3} required maxLength={10000} defaultValue={question?.text ?? ""} />
      </Field>

      {choice && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-slate-700">
            Options ({type === "mcq_single" ? "tick the one correct answer" : "tick every correct answer"})
          </legend>
          {options.map((option, index) => (
            <div key={index} className="flex items-center gap-2">
              <input
                type={type === "mcq_single" ? "radio" : "checkbox"}
                name="correct"
                aria-label={`Option ${String.fromCharCode(65 + index)} is correct`}
                checked={option.is_correct}
                onChange={(e) => updateOption(index, { is_correct: e.target.checked })}
              />
              <span className="w-5 text-sm font-medium text-slate-500">{String.fromCharCode(65 + index)}</span>
              <Input
                value={option.text}
                maxLength={1000}
                onChange={(e) => updateOption(index, { text: e.target.value })}
                placeholder="Option text"
              />
              {options.length > 2 && (
                <Button variant="ghost" onClick={() => setOptions((c) => c.filter((_, i) => i !== index))}>
                  Remove
                </Button>
              )}
            </div>
          ))}
          {options.length < 10 && (
            <Button variant="secondary" onClick={() => setOptions((c) => [...c, { text: "", is_correct: false }])}>
              Add option
            </Button>
          )}
        </fieldset>
      )}

      {type === "true_false" && (
        <fieldset className="flex gap-6 text-sm">
          <legend className="mb-2 text-sm font-medium text-slate-700">Correct answer</legend>
          <label className="flex items-center gap-2">
            <input type="radio" checked={trueIsCorrect} onChange={() => setTrueIsCorrect(true)} /> True
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" checked={!trueIsCorrect} onChange={() => setTrueIsCorrect(false)} /> False
          </label>
        </fieldset>
      )}

      {type === "fill_blank" && (
        <Field label="Accepted answers" hint="One per line. Matching ignores capital letters and extra spaces.">
          <Textarea name="accepted" rows={3} required defaultValue={question?.accepted_answers.join("\n") ?? ""} />
        </Field>
      )}

      {(type === "short_answer" || type === "long_answer" || type === "file_upload") && (
        <Alert tone="info">You will mark this answer yourself from Pending evaluation.</Alert>
      )}

      <Field label="Explanation (optional)" hint="Shown to students in the review after the result.">
        <Textarea name="explanation" rows={2} maxLength={5000} defaultValue={question?.explanation ?? ""} />
      </Field>
      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>
          {busy ? "Saving…" : question ? "Save question" : "Add question"}
        </Button>
        <Button variant="secondary" onClick={() => onDone(null)} disabled={busy}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
