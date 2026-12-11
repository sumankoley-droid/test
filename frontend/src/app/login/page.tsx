import type { Metadata } from "next";
import Link from "next/link";

import { LoginForm } from "@/components/auth/login-form";
import { Card } from "@/components/ui/card";

export const metadata: Metadata = { title: "Log in" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Only same-site paths, so ?next= can't send users to another website. */
function safeNext(value: string | string[] | undefined): string | undefined {
  if (typeof value !== "string" || !value.startsWith("/")) return undefined;
  return value.startsWith("//") || value.startsWith("/\\") ? undefined : value;
}

export default async function LoginPage({ searchParams }: Props) {
  const { next } = await searchParams;
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card className="space-y-6 p-8">
        <h1 className="text-2xl font-semibold">Log in</h1>
        <LoginForm next={safeNext(next)} />
        <p className="text-sm text-slate-600">
          New here?{" "}
          <Link href="/register" className="font-medium text-brand-700">
            Create a student account
          </Link>{" "}
          or{" "}
          <Link href="/become-a-tutor" className="font-medium text-brand-700">
            become a tutor
          </Link>
          .
        </p>
      </Card>
    </div>
  );
}
