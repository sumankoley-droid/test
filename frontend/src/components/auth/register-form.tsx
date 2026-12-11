"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import type { AuthResponse } from "@/types/api";

/** Student sign-up, or step 1 of "Become a Tutor" (teaching details come next). */
export function RegisterForm({ role }: { role: "student" | "teacher" }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSubmitting(true);
    setError(null);
    try {
      await api<AuthResponse>(`/auth/register/${role}`, {
        method: "POST",
        json: {
          name: form.get("name"),
          email: form.get("email"),
          phone: form.get("phone"),
          password: form.get("password"),
        },
      });
      router.replace(role === "teacher" ? "/teacher/profile" : "/student");
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      <Field label="Full name">
        <Input name="name" autoComplete="name" required minLength={2} maxLength={120} />
      </Field>
      <Field label="Email">
        <Input name="email" type="email" autoComplete="email" required />
      </Field>
      <Field label="Mobile number" hint="10 digits, or with country code">
        <Input name="phone" type="tel" autoComplete="tel" required />
      </Field>
      <Field label="Password" hint="At least 8 characters">
        <Input name="password" type="password" autoComplete="new-password" required minLength={8} />
      </Field>
      <Button type="submit" disabled={submitting} size="lg" className="w-full">
        {submitting ? "Creating account…" : role === "teacher" ? "Continue" : "Create account"}
      </Button>
    </form>
  );
}
