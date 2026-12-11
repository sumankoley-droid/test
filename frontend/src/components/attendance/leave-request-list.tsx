"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate, formatDateTime, formatDay } from "@/lib/format";
import type { LeaveRequest } from "@/types/attendance";

export function LeaveRequestList({
  requests,
  viewer,
}: {
  requests: LeaveRequest[];
  viewer: "student" | "teacher";
}) {
  if (requests.length === 0) return <EmptyState title="No leave requests" />;
  return (
    <ul className="space-y-3">
      {requests.map((request) => (
        <li key={request.id}>
          <LeaveCard request={request} viewer={viewer} />
        </li>
      ))}
    </ul>
  );
}

function LeaveCard({ request, viewer }: { request: LeaveRequest; viewer: "student" | "teacher" }) {
  const router = useRouter();
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function act(action: "approve" | "reject" | "cancel") {
    setBusy(true);
    setError(null);
    try {
      await api(`/leave-requests/${request.id}/${action}`, {
        method: "POST",
        json: action === "cancel" ? undefined : { note: note || null },
      });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  const what = request.class_title
    ? `${request.class_title} · ${formatDateTime(request.class_starts_at)}`
    : `All classes on ${request.leave_date ? formatDay(request.leave_date) : "—"}`;
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold">
            {viewer === "teacher" ? request.student_name : request.teacher_name}
          </p>
          <p className="text-sm text-slate-600">{what}</p>
          <p className="text-xs text-slate-500">Asked {formatDate(request.created_at)}</p>
        </div>
        <StatusBadge status={request.status} />
      </div>
      <p className="whitespace-pre-line text-sm">{request.reason}</p>
      {request.teacher_note && <p className="text-sm text-slate-600">Teacher&apos;s note: {request.teacher_note}</p>}
      {error && <Alert>{error}</Alert>}
      {request.status === "pending" && viewer === "teacher" && (
        <div className="flex flex-wrap items-center gap-2">
          <Input
            aria-label="Note to the student"
            placeholder="Note to the student (optional)"
            value={note}
            maxLength={255}
            onChange={(e) => setNote(e.target.value)}
            className="max-w-sm"
          />
          <Button disabled={busy} onClick={() => act("approve")}>
            Approve
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => act("reject")}>
            Reject
          </Button>
        </div>
      )}
      {request.status === "pending" && viewer === "student" && (
        <Button variant="secondary" disabled={busy} onClick={() => act("cancel")}>
          Withdraw request
        </Button>
      )}
    </Card>
  );
}
