"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { SettingInfo } from "@/types/api";

export function SettingsForm({ settings }: { settings: SettingInfo[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const groups = [...new Set(settings.map((s) => s.group))];

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const values: Record<string, number | boolean | string> = {};
    for (const setting of settings) {
      if (setting.kind === "bool") values[setting.key] = form.get(setting.key) === "on";
      else if (setting.kind === "text") values[setting.key] = String(form.get(setting.key) ?? "");
      else values[setting.key] = Number(form.get(setting.key));
    }
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await api("/admin/settings", { method: "PUT", json: { values } });
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-6">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Settings saved.</Alert>}
      {groups.map((group) => (
        <Card key={group} className="space-y-4">
          <h2 className="text-lg font-semibold">{group}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {settings
              .filter((s) => s.group === group)
              .map((setting) =>
                setting.kind === "bool" ? (
                  <label key={setting.key} className="flex items-center gap-2 text-sm font-medium text-slate-700">
                    <input type="checkbox" name={setting.key} defaultChecked={setting.value === true} />
                    {setting.label}
                  </label>
                ) : (
                  <Field key={setting.key} label={setting.label}>
                    <Input
                      name={setting.key}
                      type={setting.kind === "text" ? "text" : "number"}
                      step={setting.kind === "int" ? 1 : "any"}
                      min={setting.minimum ?? undefined}
                      max={setting.maximum ?? undefined}
                      defaultValue={String(setting.value)}
                    />
                  </Field>
                ),
              )}
          </div>
        </Card>
      ))}
      <Button type="submit" disabled={busy}>
        {busy ? "Saving…" : "Save settings"}
      </Button>
    </form>
  );
}
