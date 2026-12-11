"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button, buttonClass } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate, formatDay } from "@/lib/format";
import { CERTIFICATE_TYPE_LABEL, type Certificate } from "@/types/certificates";

import { CertificateStatusBadge } from "./certificate-status-badge";

type Viewer = "student" | "teacher" | "admin";

export function CertificateList({ certificates, viewer }: { certificates: Certificate[]; viewer: Viewer }) {
  if (certificates.length === 0) {
    return (
      <EmptyState title="No certificates yet">
        {viewer === "student"
          ? "Certificates appear here when you complete a tuition or pass a test."
          : "Certificates are issued automatically when tuitions are completed and tests are passed."}
      </EmptyState>
    );
  }
  return (
    <ul className="space-y-3">
      {certificates.map((certificate) => (
        <li key={certificate.id}>
          <CertificateCard certificate={certificate} viewer={viewer} />
        </li>
      ))}
    </ul>
  );
}

function CertificateCard({ certificate, viewer }: { certificate: Certificate; viewer: Viewer }) {
  const router = useRouter();
  const [copied, setCopied] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(certificate.verify_url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError(`Copy this link: ${certificate.verify_url}`);
    }
  }

  async function revoke() {
    if (reason.trim().length < 5) {
      setError("Write a reason of at least 5 characters. The student will see it.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/certificates/${certificate.id}/revoke`, { method: "POST", json: { reason: reason.trim() } });
      setRevoking(false);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const details = [
    certificate.score_text && `Score ${certificate.score_text}`,
    certificate.grade && `Grade ${certificate.grade}`,
    certificate.rank && `Rank ${certificate.rank}`,
    certificate.period_start &&
      `${formatDay(certificate.period_start)}${certificate.period_end ? ` to ${formatDay(certificate.period_end)}` : ""}`,
  ].filter(Boolean);

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {CERTIFICATE_TYPE_LABEL[certificate.type]} · {certificate.number}
          </p>
          <h3 className="font-semibold">{certificate.title}</h3>
          <p className="text-sm text-slate-600">
            {viewer !== "student" && <>{certificate.student_name} · </>}
            {viewer !== "teacher" && certificate.teacher_name && <>{certificate.teacher_name} · </>}
            Issued {formatDate(certificate.issued_at)}
          </p>
          {details.length > 0 && <p className="text-sm text-slate-600">{details.join(" · ")}</p>}
        </div>
        <CertificateStatusBadge status={certificate.status} />
      </div>

      {certificate.status === "revoked" && (
        <Alert tone="warning">
          Revoked {formatDate(certificate.revoked_at)}
          {certificate.revoke_reason ? `: ${certificate.revoke_reason}` : ""}
        </Alert>
      )}
      {error && <Alert>{error}</Alert>}

      <div className="flex flex-wrap gap-2">
        <a
          href={`/api/v1/certificates/${certificate.id}/pdf`}
          target="_blank"
          rel="noreferrer"
          className={buttonClass("secondary")}
        >
          Download PDF
        </a>
        <Button variant="ghost" onClick={copyLink}>
          {copied ? "Link copied" : "Copy verification link"}
        </Button>
        {viewer === "admin" && certificate.status === "valid" && !revoking && (
          <Button variant="danger" onClick={() => setRevoking(true)}>
            Revoke
          </Button>
        )}
      </div>

      {revoking && (
        <div className="space-y-2 rounded-lg bg-red-50 p-3">
          <Field label="Reason for revoking">
            <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={255} />
          </Field>
          <div className="flex gap-2">
            <Button variant="danger" onClick={revoke} disabled={busy}>
              Revoke certificate
            </Button>
            <Button variant="secondary" onClick={() => setRevoking(false)} disabled={busy}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
