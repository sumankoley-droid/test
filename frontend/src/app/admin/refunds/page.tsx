import type { Metadata } from "next";

import { AdminRefundList } from "@/components/fees/admin-refund-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { Refund } from "@/types/payments";

export const metadata: Metadata = { title: "Refunds" };

const STATUSES = [
  { value: "requested", label: "Waiting for a decision" },
  { value: "approved", label: "With the gateway" },
  { value: "processed", label: "Processed" },
  { value: "rejected", label: "Rejected" },
  { value: "failed", label: "Failed" },
  { value: "all", label: "All" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminRefundsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "requested";
  const page = Math.max(1, Number(raw.page) || 1);
  const filter = status === "all" ? "" : `&status=${status}`;
  const refunds = await serverApi<Page<Refund>>(`/admin/finance/refunds?page=${page}&page_size=25${filter}`);

  return (
    <>
      <PageHeader
        title="Refunds"
        description="Refund a payment from the Payments page. Requests listed here, such as a fee paid twice, need your decision."
      />
      <LinkTabs basePath="/admin/refunds" current={status} options={STATUSES} />
      <AdminRefundList refunds={refunds.items} />
      <Pagination page={page} pageSize={25} total={refunds.total} basePath="/admin/refunds" params={{ status }} />
    </>
  );
}
