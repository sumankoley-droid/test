"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";

export function VerifyForm({ defaultValue = "" }: { defaultValue?: string }) {
  const router = useRouter();
  const [number, setNumber] = useState(defaultValue);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = number.trim().toUpperCase();
    if (value) router.push(`/verify-certificate/${encodeURIComponent(value)}`);
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
      <div className="flex-1">
        <Field label="Certificate number" hint="Printed at the bottom of the certificate, e.g. TH-2026-000123">
          <Input value={number} onChange={(e) => setNumber(e.target.value)} required maxLength={40} />
        </Field>
      </div>
      <Button type="submit" className="sm:mb-5">
        Verify
      </Button>
    </form>
  );
}
