import type { Metadata } from "next";

import { VerifyForm } from "@/components/certificates/verify-form";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { formatDay } from "@/lib/format";
import { CERTIFICATE_TYPE_LABEL, type VerificationResult } from "@/types/certificates";

export const metadata: Metadata = { title: "Certificate verification" };

type Props = { params: Promise<{ number: string }> };

async function lookUp(number: string): Promise<VerificationResult | null> {
  try {
    return await serverApi<VerificationResult>(`/certificates/verify/${encodeURIComponent(number)}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export default async function VerificationResultPage({ params }: Props) {
  const number = decodeURIComponent((await params).number).trim().toUpperCase();
  const result = await lookUp(number);

  return (
    <div className="mx-auto max-w-xl space-y-6 px-4 py-12">
      <Card className="space-y-5 p-8">
        <p className="text-sm text-slate-500">Certificate {number}</p>
        {result === null ? (
          <>
            <h1 className="text-2xl font-semibold">Not found</h1>
            <Alert>No TutorNest certificate has this number. Check it against the certificate and try again.</Alert>
          </>
        ) : (
          <>
            <h1 className={`text-2xl font-semibold ${result.valid ? "text-emerald-700" : "text-red-700"}`}>
              {result.valid ? "Valid certificate" : "Revoked certificate"}
            </h1>
            {!result.valid && (
              <Alert>
                This certificate was revoked{result.revoked_on ? ` on ${formatDay(result.revoked_on)}` : ""} and is no
                longer valid.
              </Alert>
            )}
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Student</dt>
                <dd className="font-medium">{result.student_name}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Certificate</dt>
                <dd>{CERTIFICATE_TYPE_LABEL[result.type]}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Course or test</dt>
                <dd>{result.title}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Issued on</dt>
                <dd>{formatDay(result.issued_on)}</dd>
              </div>
            </dl>
          </>
        )}
      </Card>
      <Card className="space-y-3">
        <h2 className="font-semibold">Check another certificate</h2>
        <VerifyForm />
      </Card>
    </div>
  );
}
