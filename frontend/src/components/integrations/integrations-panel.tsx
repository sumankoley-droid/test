"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { IntegrationStatus } from "@/types/integrations";

export function IntegrationsPanel({ status }: { status: IntegrationStatus }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function connectGoogle() {
    setBusy(true);
    setError(null);
    try {
      const { authorize_url } = await api<{ authorize_url: string }>("/integrations/google/connect");
      window.location.href = authorize_url; // Google's consent page, which returns here
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  async function disconnectGoogle() {
    if (!window.confirm("Disconnect your Google account? New classes will need a pasted Meet link.")) return;
    setBusy(true);
    try {
      await api("/integrations/google", { method: "DELETE" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function saveZoom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("zoom_email") ?? "").trim();
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await api("/integrations/zoom", { method: "PUT", json: { user_email: email || null } });
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}

      <Card className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold">Google Meet</h2>
            <p className="text-sm text-slate-600">
              Connect your Google account to create a Meet link automatically when you schedule a class, and to
              import attendance after it ends.
            </p>
          </div>
          <StatusPill on={status.google.connected} label={status.google.connected ? "Connected" : "Not connected"} />
        </div>
        {!status.google.configured ? (
          <Alert tone="info">Google Meet is not set up on this server yet. Paste Meet links when you schedule classes.</Alert>
        ) : status.google.connected ? (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span>
              Connected as <span className="font-medium">{status.google.account_email ?? "your Google account"}</span>
            </span>
            <Button variant="secondary" onClick={disconnectGoogle} disabled={busy}>
              Disconnect
            </Button>
          </div>
        ) : (
          <Button onClick={connectGoogle} disabled={busy}>
            Connect Google account
          </Button>
        )}
        <p className="text-xs text-slate-500">
          Google shares participants&apos; names but not their emails, so imported attendance is matched by name.
        </p>
      </Card>

      <Card className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold">Zoom</h2>
            <p className="text-sm text-slate-600">
              Zoom links are created through the platform&apos;s Zoom account. Add your Zoom email if you are a user on
              that account, so meetings are hosted by you.
            </p>
          </div>
          <StatusPill on={status.zoom.configured} label={status.zoom.configured ? "Available" : "Not set up"} />
        </div>
        {!status.zoom.configured && (
          <Alert tone="info">Zoom is not set up on this server yet. Paste Zoom links when you schedule classes.</Alert>
        )}
        {saved && <Alert tone="success">Saved.</Alert>}
        <form onSubmit={saveZoom} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <Field label="Your Zoom email (optional)">
              <Input name="zoom_email" type="email" defaultValue={status.zoom.account_email ?? ""} />
            </Field>
          </div>
          <Button type="submit" variant="secondary" disabled={busy}>
            Save
          </Button>
        </form>
      </Card>
    </div>
  );
}

function StatusPill({ on, label }: { on: boolean; label: string }) {
  return (
    <span
      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
        on ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-slate-100 text-slate-700 ring-slate-200"
      }`}
    >
      {label}
    </span>
  );
}
