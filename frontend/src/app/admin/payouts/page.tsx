import type { Metadata } from "next";

import { AdminPayoutList, BankDetailsQueue, PendingPayoutList } from "@/components/fees/admin-payouts";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { BankDetailsAdmin, PendingPayout, Payout } from "@/types/payments";

export const metadata: Metadata = { title: "Teacher payouts" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminPayoutsPage({ searchParams }: Props) {
  const page = Math.max(1, Number((await searchParams).page) || 1);
  const [bankQueue, pending, payouts] = await Promise.all([
    serverApi<BankDetailsAdmin[]>("/admin/finance/bank-details?status=pending"),
    serverApi<PendingPayout[]>("/admin/finance/payouts/pending"),
    serverApi<Page<Payout>>(`/admin/finance/payouts?page=${page}&page_size=20`),
  ]);

  return (
    <>
      <PageHeader
        title="Teacher payouts"
        description="Pay teachers their share of online payments. Create a payout, send the bank transfer, then record its reference."
      />
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Bank details to verify</h2>
        <BankDetailsQueue details={bankQueue} />
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Ready to pay</h2>
        <PendingPayoutList pending={pending} />
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Payouts</h2>
        <AdminPayoutList payouts={payouts.items} />
        <Pagination page={page} pageSize={20} total={payouts.total} basePath="/admin/payouts" params={{}} />
      </section>
    </>
  );
}
