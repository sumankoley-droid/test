"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import type { TeacherDocument } from "@/types/api";

const KIND_LABEL: Record<TeacherDocument["kind"], string> = {
  certificate: "Certificate",
  id_proof: "ID proof",
  other: "Other",
};

export function DocumentUpload({ documents }: { documents: TeacherDocument[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setBusy(true);
    setError(null);
    try {
      await api("/teachers/me/documents", { method: "POST", body: new FormData(formElement) });
      formElement.reset();
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {documents.length > 0 && (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 text-sm">
          {documents.map((doc) => (
            <li key={doc.id} className="flex justify-between gap-3 px-4 py-2">
              <span>
                {KIND_LABEL[doc.kind]}: {doc.original_name}
              </span>
              <span className="text-slate-500">{formatDate(doc.created_at)}</span>
            </li>
          ))}
        </ul>
      )}
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="grid items-end gap-3 sm:grid-cols-[160px_1fr_auto]">
        <Field label="Type">
          <Select name="kind" defaultValue="certificate">
            {Object.entries(KIND_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="File" hint="PDF, PNG or JPEG, up to 5 MB">
          <Input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg" required />
        </Field>
        <Button type="submit" disabled={busy}>
          {busy ? "Uploading…" : "Upload"}
        </Button>
      </form>
    </div>
  );
}
