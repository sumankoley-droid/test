"use client";

import { useEffect, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import type { QrCode } from "@/types/attendance";

const REFRESH_MS = 60_000; // each code is valid for 5 minutes

/** A QR code for students to scan in class (Section 17.2). A fresh code every minute, so a
 * photo of the screen cannot be used later. */
export function QrPanel({ classId }: { classId: number }) {
  const [showing, setShowing] = useState(false);
  const [qr, setQr] = useState<QrCode | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!showing) return;
    let active = true;
    const load = async () => {
      try {
        const code = await api<QrCode>(`/attendance/classes/${classId}/qr`);
        if (active) {
          setQr(code);
          setError(null);
        }
      } catch (err) {
        if (active) setError(errorMessage(err));
      }
    };
    void load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [showing, classId]);

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">QR code attendance</h2>
        <Button variant="secondary" onClick={() => setShowing((s) => !s)}>
          {showing ? "Hide QR code" : "Show QR code"}
        </Button>
      </div>
      <p className="text-sm text-slate-600">
        Students scan it with their phone while logged in. It works from shortly before class until the class ends.
      </p>
      {showing && error && <Alert tone="info">{error}</Alert>}
      {showing && qr && !error && (
        <img src={qr.data_uri} alt="Attendance QR code" className="mx-auto h-72 w-72" />
      )}
    </Card>
  );
}
