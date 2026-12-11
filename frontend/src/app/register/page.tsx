import type { Metadata } from "next";
import Link from "next/link";

import { RegisterForm } from "@/components/auth/register-form";
import { Card } from "@/components/ui/card";

export const metadata: Metadata = { title: "Create a student account" };

export default function RegisterPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card className="space-y-6 p-8">
        <div>
          <h1 className="text-2xl font-semibold">Create a student account</h1>
          <p className="mt-1 text-sm text-slate-600">Search verified teachers and book tuition.</p>
        </div>
        <RegisterForm role="student" />
        <p className="text-sm text-slate-600">
          Already registered?{" "}
          <Link href="/login" className="font-medium text-brand-700">
            Log in
          </Link>
        </p>
      </Card>
    </div>
  );
}
