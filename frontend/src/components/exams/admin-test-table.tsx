"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import type { AdminExamRow } from "@/types/exams";

import { ExamStatusBadge } from "./exam-status-badge";

/** All tests on the platform (Section 2): view results, remove inappropriate ones. */
export function AdminTestTable({ tests }: { tests: AdminExamRow[] }) {
  const router = useRouter();
  const [removing, setRemoving] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function remove(examId: number) {
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/exams/${examId}/remove`, { method: "POST", json: { reason: reason.trim() } });
      setRemoving(null);
      setReason("");
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (tests.length === 0) return <EmptyState title="No tests found" />;

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
            <tr>
              <th className="px-4 py-3">Test</th>
              <th className="px-4 py-3">Teacher</th>
              <th className="px-4 py-3">Window</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Attempts</th>
              <th className="px-4 py-3">Average</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tests.map((test) => (
              <tr key={test.id} className="align-top">
                <td className="px-4 py-3">
                  <p className="font-medium">{test.title}</p>
                  <p className="text-xs text-slate-500">
                    {test.subject} · {test.question_count} questions
                  </p>
                  {test.removed_reason && <p className="text-xs text-red-700">Removed: {test.removed_reason}</p>}
                </td>
                <td className="px-4 py-3">{test.teacher_name}</td>
                <td className="px-4 py-3 text-xs">
                  {formatDateTime(test.starts_at)}
                  <br />
                  {formatDateTime(test.ends_at)}
                </td>
                <td className="px-4 py-3">
                  <ExamStatusBadge status={test.status} removed={test.removed} />
                </td>
                <td className="px-4 py-3">
                  {test.attempt_count} / {test.assigned_count}
                </td>
                <td className="px-4 py-3">{test.average_percentage === null ? "—" : `${test.average_percentage}%`}</td>
                <td className="space-y-2 px-4 py-3 text-right">
                  <Link href={`/admin/tests/${test.id}`} className="text-brand-700 hover:underline">
                    Results
                  </Link>
                  {!test.removed &&
                    (removing === test.id ? (
                      <div className="space-y-2 text-left">
                        <textarea
                          className="w-56 rounded-lg border border-slate-300 p-2 text-sm"
                          rows={2}
                          placeholder="Reason (the teacher sees it)"
                          value={reason}
                          onChange={(e) => setReason(e.target.value)}
                        />
                        <div className="flex gap-2">
                          <Button variant="danger" disabled={busy || reason.trim().length < 5} onClick={() => remove(test.id)}>
                            Remove
                          </Button>
                          <Button variant="secondary" onClick={() => setRemoving(null)}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <Button variant="ghost" className="text-red-700" onClick={() => setRemoving(test.id)}>
                        Remove
                      </Button>
                    ))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
