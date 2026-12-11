import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/auth/auth-shell";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = { title: "Create a student account" };

export default function RegisterPage() {
  return (
    <AuthShell
      title="Create a student account"
      subtitle="Search verified tutors and send booking requests."
      board={{
        heading: "What a student account gives you",
        points: [
          "Book verified home and online tutors",
          "Online classes, tests and progress in one place",
          "Fees, receipts and certificates you can download",
        ],
      }}
      footer={
        <>
          Already registered?{" "}
          <Link href="/login" className="font-medium text-brand-700 hover:underline">
            Log in
          </Link>
          . Want to teach?{" "}
          <Link href="/become-a-tutor" className="font-medium text-brand-700 hover:underline">
            Become a tutor
          </Link>
          .
        </>
      }
    >
      <RegisterForm role="student" />
    </AuthShell>
  );
}
