"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";

/** The teacher's signature, printed on their students' certificates. */
export function SignatureUpload({ hasSignature }: { hasSignature: boolean }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0); // refreshes the preview image after an upload

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setBusy(true);
    setError(null);
    try {
      await api("/certificates/teacher-signature", { method: "PUT", body: new FormData(formElement) });
      formElement.reset();
      setVersion((v) => v + 1);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("Remove your signature from future certificates?")) return;
    setBusy(true);
    try {
      await api("/certificates/teacher-signature", { method: "DELETE" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      {hasSignature ? (
        <div className="flex flex-wrap items-center gap-4">
          <img
            src={`/api/v1/certificates/teacher-signature/image?v=${version}`}
            alt="Your signature"
            className="h-14 max-w-56 rounded border border-slate-200 bg-white object-contain p-1"
          />
          <Button variant="ghost" onClick={remove} disabled={busy}>
            Remove
          </Button>
        </div>
      ) : (
        <p className="text-sm text-slate-600">No signature yet. Certificates show your name without one.</p>
      )}
      <form onSubmit={upload} className="flex flex-wrap items-end gap-3">
        <Field label={hasSignature ? "Replace signature" : "Upload signature"} hint="PNG or JPEG, dark ink on a white or clear background">
          <Input name="file" type="file" accept="image/png,image/jpeg" required />
        </Field>
        <Button type="submit" disabled={busy}>
          {busy ? "Uploading…" : "Upload"}
        </Button>
      </form>
    </div>
  );
}
