"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ATTENDANCE_LABEL } from "@/components/classes/labels";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import type { ScanResult } from "@/types/attendance";

/** Marks attendance as soon as the student opens the scanned QR link. */
export function ScanConfirm({ token }: { token: string }) {
  const [result, setResult] = useState<ScanResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return; // development renders effects twice
    sent.current = true;
    api<ScanResult>("/attendance/scan", { method: "POST", json: { token } })
      .then(setResult)
      .catch((err: unknown) => setError(errorMessage(err)));
  }, [token]);

  if (error) {
    return (
      <div className="space-y-4">
        <Alert>{error}</Alert>
        <Link href="/student/classes" className={buttonClass("secondary")}>
          My classes
        </Link>
      </div>
    );
  }
  if (!result) return <p className="text-slate-600">Marking your attendance…</p>;
  return (
    <div className="space-y-4">
      <Alert tone="success">
        You are marked <strong>{ATTENDANCE_LABEL[result.status]}</strong> for {result.class_title}.
      </Alert>
      <Link href="/student/attendance" className={buttonClass("secondary")}>
        My attendance
      </Link>
    </div>
  );
}
