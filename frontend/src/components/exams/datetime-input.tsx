"use client";

import { useEffect, useState } from "react";

import { Input } from "@/components/ui/field";
import { toDateTimeLocal } from "@/lib/format";

/**
 * A datetime-local input showing a UTC time in the browser's time zone. The value is filled in
 * after mount, because the server renders in a different time zone than the browser.
 */
export function DateTimeInput({ name, value, required }: { name: string; value?: string | null; required?: boolean }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return (
    <Input
      key={mounted ? "client" : "server"}
      type="datetime-local"
      name={name}
      required={required}
      defaultValue={mounted && value ? toDateTimeLocal(value) : undefined}
    />
  );
}
