import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";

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
    <AuthShell
      title="Log in"
      subtitle="Students, teachers and admins use the same login."
      board={{
        heading: "Pick up where you left off",
        points: [
          "Join today's classes from your dashboard",
          "See test results, attendance and progress",
          "Pay fees and download receipts",
        ],
      }}
      footer={
        <>
          New to TutorNest?{" "}
          <Link href="/register" className="font-medium text-brand-700 hover:underline">
            Create a student account
          </Link>{" "}
          or{" "}
          <Link href="/become-a-tutor" className="font-medium text-brand-700 hover:underline">
            become a tutor
          </Link>
          .
        </>
      }
    >
      <LoginForm next={safeNext(next)} />
    </AuthShell>
  );
}
