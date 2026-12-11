import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { VerifyForm } from "@/components/certificates/verify-form";
import { Card } from "@/components/ui/card";

export const metadata: Metadata = { title: "Verify a certificate" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function VerifyCertificatePage({ searchParams }: Props) {
  const { number } = await searchParams;
  if (typeof number === "string" && number.trim()) {
    redirect(`/verify-certificate/${encodeURIComponent(number.trim().toUpperCase())}`);
  }
  return (
    <div className="mx-auto max-w-xl px-4 py-12">
      <Card className="space-y-6 p-8">
        <div>
          <h1 className="text-2xl font-semibold">Verify a certificate</h1>
          <p className="mt-1 text-sm text-slate-600">
            Enter the number printed on a TutorNest certificate, or scan its QR code, to check that it is genuine.
          </p>
        </div>
        <VerifyForm />
      </Card>
    </div>
  );
}
