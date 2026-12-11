"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import type { AttemptState } from "@/types/exams";

export function StartTestButton({ examId, resume }: { examId: number; resume: boolean }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="space-y-2">
      {error && <Alert>{error}</Alert>}
      <Button
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setError(null);
          try {
            await api<AttemptState>(`/exams/${examId}/attempts`, { method: "POST" });
            router.push(`/student/tests/${examId}/attempt`);
          } catch (err) {
            setError(errorMessage(err));
            setBusy(false);
          }
        }}
      >
        {busy ? "Opening…" : resume ? "Resume test" : "Start test"}
      </Button>
    </div>
  );
}
