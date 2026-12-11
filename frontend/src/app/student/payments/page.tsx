import type { Metadata } from "next";

import { PaymentTable } from "@/components/fees/payment-table";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { Payment } from "@/types/payments";

export const metadata: Metadata = { title: "Payment history" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function StudentPaymentsPage({ searchParams }: Props) {
  const page = Math.max(1, Number((await searchParams).page) || 1);
  const payments = await serverApi<Page<Payment>>(`/fees/payments?page=${page}&page_size=20`);
  return (
    <>
      <PageHeader title="Payment history" description="Every payment with its receipt. Failed attempts are listed too." />
      <PaymentTable payments={payments.items} viewer="student" />
      <Pagination page={page} pageSize={20} total={payments.total} basePath="/student/payments" params={{}} />
    </>
  );
}
