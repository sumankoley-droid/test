"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { MODE_LABEL } from "@/lib/constants";
import type { TeacherOwnProfile } from "@/types/api";

const splitList = (value: FormDataEntryValue | null) =>
  String(value ?? "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

export function TeacherProfileForm({ profile }: { profile: TeacherOwnProfile }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await api<TeacherOwnProfile>("/teachers/me/profile", {
        method: "PUT",
        json: {
          subjects: splitList(form.get("subjects")),
          classes: splitList(form.get("classes")),
          qualification: form.get("qualification"),
          experience_years: Number(form.get("experience_years")),
          monthly_fee: form.get("monthly_fee"),
          one_time_fee: form.get("one_time_fee") || null,
          per_class_fee: form.get("per_class_fee") || null,
          mode: form.get("mode"),
          city: form.get("city"),
          area: form.get("area") || null,
          bio: form.get("bio") || null,
        },
      });
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Profile saved.</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Subjects" hint="Separate with commas, e.g. Maths, Physics">
          <Input name="subjects" required defaultValue={profile.subjects.join(", ")} />
        </Field>
        <Field label="Classes or boards" hint="e.g. Class 9–10 CBSE, Class 12 ISC">
          <Input name="classes" defaultValue={profile.classes.join(", ")} />
        </Field>
        <Field label="Qualification">
          <Input name="qualification" required maxLength={255} defaultValue={profile.qualification ?? ""} />
        </Field>
        <Field label="Experience (years)">
          <Input name="experience_years" type="number" min={0} max={60} required defaultValue={profile.experience_years ?? 0} />
        </Field>
        <Field label="Monthly fee (₹)">
          <Input name="monthly_fee" type="number" min={0} step="1" required defaultValue={profile.monthly_fee ?? ""} />
        </Field>
        <Field label="One-time course fee (₹, optional)" hint="For a short course, billed once">
          <Input name="one_time_fee" type="number" min={0} step="1" defaultValue={profile.one_time_fee ?? ""} />
        </Field>
        <Field label="Per-class fee (₹, optional)" hint="Billed monthly for the classes attended">
          <Input name="per_class_fee" type="number" min={0} step="1" defaultValue={profile.per_class_fee ?? ""} />
        </Field>
        <Field label="Mode">
          <Select name="mode" required defaultValue={profile.mode ?? "both"}>
            {(["online", "offline", "both"] as const).map((mode) => (
              <option key={mode} value={mode}>
                {MODE_LABEL[mode]}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="City">
          <Input name="city" required maxLength={100} defaultValue={profile.city ?? ""} />
        </Field>
        <Field label="Area (optional)">
          <Input name="area" maxLength={100} defaultValue={profile.area ?? ""} />
        </Field>
      </div>
      <Field label="About you (optional)">
        <Textarea name="bio" rows={4} maxLength={3000} defaultValue={profile.bio ?? ""} />
      </Field>
      <Button type="submit" disabled={busy}>
        {busy ? "Saving…" : profile.status === "rejected" ? "Save and resubmit" : "Save profile"}
      </Button>
    </form>
  );
}
