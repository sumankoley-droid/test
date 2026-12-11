import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/auth/auth-shell";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = { title: "Become a tutor" };

export default function BecomeATutorPage() {
  return (
    <AuthShell
      title="Become a tutor"
      subtitle="Start with your account. You add your teaching details and documents next."
      board={{
        heading: "How verification works",
        steps: true,
        points: [
          "Create your account",
          "Add your subjects, fees and certificates",
          "Our team reviews your profile and documents",
          "Your profile goes live and students can book you",
        ],
      }}
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-brand-700 hover:underline">
            Log in
          </Link>
          .
        </>
      }
    >
      <RegisterForm role="teacher" />
    </AuthShell>
  );
}
