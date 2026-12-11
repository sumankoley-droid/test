"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { MODE_LABEL } from "@/lib/constants";
import { formatDate, formatINR } from "@/lib/format";
import type { TeacherAdminView } from "@/types/api";

export function TeacherReviewList({ teachers }: { teachers: TeacherAdminView[] }) {
  if (teachers.length === 0) return <EmptyState title="No teachers in this list" />;
  return (
    <ul className="space-y-4">
      {teachers.map((teacher) => (
        <li key={teacher.id}>
          <TeacherReviewCard teacher={teacher} />
        </li>
      ))}
    </ul>
  );
}

function TeacherReviewCard({ teacher }: { teacher: TeacherAdminView }) {
  const router = useRouter();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function act(action: "approve" | "reject" | "suspend" | "reinstate") {
    const needsReason = action === "reject" || action === "suspend";
    if (needsReason && reason.trim().length < 5) {
      setError("Write a reason of at least 5 characters. The teacher will see it.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/teachers/${teacher.id}/${action}`, {
        method: "POST",
        json: needsReason ? { reason: reason.trim() } : {},
      });
      setReason("");
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">{teacher.name}</h3>
          <p className="flex flex-wrap gap-x-4 text-sm text-slate-600">
            <span>{teacher.user.email}</span>
            <span>{teacher.user.phone}</span>
            <span>Joined {formatDate(teacher.created_at)}</span>
          </p>
        </div>
        <StatusBadge status={teacher.status} />
      </div>

      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        <Item label="Subjects">{teacher.subjects.join(", ") || "—"}</Item>
        <Item label="Classes">{teacher.classes.join(", ") || "—"}</Item>
        <Item label="Qualification">{teacher.qualification ?? "—"}</Item>
        <Item label="Experience">{teacher.experience_years ?? "—"} years</Item>
        <Item label="Fee">{formatINR(teacher.monthly_fee)} / month</Item>
        <Item label="Mode and city">
          {teacher.mode ? MODE_LABEL[teacher.mode] : "—"}, {teacher.city ?? "—"}
        </Item>
      </dl>
      {teacher.bio && <p className="whitespace-pre-line text-sm text-slate-700">{teacher.bio}</p>}

      <div className="text-sm">
        <p className="text-xs text-slate-500">Documents</p>
        {teacher.documents.length === 0 ? (
          <p>None uploaded</p>
        ) : (
          <ul className="mt-1 flex flex-wrap gap-3">
            {teacher.documents.map((doc) => (
              <li key={doc.id}>
                <a
                  href={`/api/v1/admin/teachers/${teacher.id}/documents/${doc.id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-brand-700 underline"
                >
                  {doc.original_name}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>

      {teacher.admin_note && <Alert tone="warning">Note: {teacher.admin_note}</Alert>}
      {!teacher.is_profile_complete && teacher.status === "pending" && (
        <Alert tone="info">The profile is incomplete, so it cannot be approved yet.</Alert>
      )}
      {error && <Alert>{error}</Alert>}

      {(teacher.status === "pending" || teacher.status === "approved") && (
        <Field label={teacher.status === "pending" ? "Reason, if rejecting" : "Reason, if suspending"}>
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={1000} />
        </Field>
      )}
      <div className="flex flex-wrap gap-2">
        {teacher.status === "pending" && (
          <>
            <Button disabled={busy || !teacher.is_profile_complete} onClick={() => act("approve")}>
              Approve
            </Button>
            <Button variant="danger" disabled={busy} onClick={() => act("reject")}>
              Reject
            </Button>
          </>
        )}
        {teacher.status === "approved" && (
          <Button variant="danger" disabled={busy} onClick={() => act("suspend")}>
            Suspend
          </Button>
        )}
        {teacher.status === "suspended" && (
          <Button disabled={busy} onClick={() => act("reinstate")}>
            Reinstate
          </Button>
        )}
      </div>
    </Card>
  );
}

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
