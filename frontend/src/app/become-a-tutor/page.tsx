import type { Metadata } from "next";

import { RegisterForm } from "@/components/auth/register-form";
import { Card } from "@/components/ui/card";

export const metadata: Metadata = { title: "Become a tutor" };

export default function BecomeATutorPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <Card className="space-y-6 p-8">
        <div>
          <h1 className="text-2xl font-semibold">Become a tutor</h1>
          <p className="mt-1 text-sm text-slate-600">
            Create your account, then add your teaching details and documents. Our team verifies
            every profile before students can see it.
          </p>
        </div>
        <RegisterForm role="teacher" />
      </Card>
    </div>
  );
}
