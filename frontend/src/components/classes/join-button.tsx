"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import type { JoinInfo } from "@/types/classes";

/** Join (Section 14.4): active from shortly before the class until it ends. The server checks
 * the window again and records attendance; the link is only ever sent by that request. */
export function JoinButton({
  classId,
  canJoin,
  opensAt,
  endsAt,
}: {
  classId: number;
  canJoin: boolean;
  opensAt: string;
  endsAt: string;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(canJoin);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<JoinInfo | null>(null);

  // Keep the button in step with the clock while the page stays open.
  useEffect(() => {
    const check = () => {
      const now = Date.now();
      setOpen(now >= Date.parse(opensAt) && now < Date.parse(endsAt));
    };
    const timer = window.setInterval(check, 30_000);
    return () => window.clearInterval(timer);
  }, [opensAt, endsAt]);

  async function join() {
    // Open the tab during the click, so pop-up blockers allow it; point it at the meeting after.
    const tab = window.open("", "_blank");
    setBusy(true);
    setError(null);
    try {
      const result = await api<JoinInfo>(`/classes/${classId}/join`, { method: "POST" });
      setInfo(result);
      if (tab) {
        tab.opener = null;
        tab.location.href = result.meeting_url;
      }
      router.refresh();
    } catch (err) {
      tab?.close();
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (!open && !info) {
    return <span className="text-xs text-slate-500">Join opens {formatDateTime(opensAt)}</span>;
  }
  return (
    <div className="flex flex-col items-end gap-1">
      <Button onClick={join} disabled={busy}>
        {busy ? "Joining…" : "Join class"}
      </Button>
      {info && (
        <a href={info.meeting_url} target="_blank" rel="noopener noreferrer" className="text-xs text-brand-700 underline">
          Open the meeting again
        </a>
      )}
      {info?.meeting_id && <span className="text-xs text-slate-500">Meeting ID: {info.meeting_id}</span>}
      {info?.passcode && <span className="text-xs text-slate-500">Passcode: {info.passcode}</span>}
      {error && <span className="max-w-xs text-right text-xs text-red-700">{error}</span>}
    </div>
  );
}
