import type { Metadata } from "next";

import { BankDetailsForm } from "@/components/fees/bank-details-form";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { BankDetails } from "@/types/payments";

export const metadata: Metadata = { title: "Bank details" };

export default async function TeacherBankDetailsPage() {
  const details = await serverApi<BankDetails | null>("/fees/bank-details");
  return (
    <>
      <PageHeader
        title="Bank details"
        description="Where your payouts are sent. The admin verifies every change before the next payout."
      />
      <BankDetailsForm details={details} />
    </>
  );
}
