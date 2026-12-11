import type { Metadata } from "next";

import { AdminPaymentList } from "@/components/fees/admin-payment-list";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { Payment } from "@/types/payments";

export const metadata: Metadata = { title: "Payments" };

const STATUSES = ["paid", "partially_refunded", "refunded", "failed", "created"];
const CHANNELS = ["online", "offline"];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminPaymentsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const filters: Record<string, string> = {};
  if (typeof raw.status === "string" && STATUSES.includes(raw.status)) filters.status = raw.status;
  if (typeof raw.channel === "string" && CHANNELS.includes(raw.channel)) filters.channel = raw.channel;
  if (typeof raw.month === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(raw.month)) filters.month = raw.month;
  if (typeof raw.q === "string" && raw.q.trim()) filters.q = raw.q.trim().slice(0, 100);
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ ...filters, page: String(page), page_size: "25" });
  const payments = await serverApi<Page<Payment>>(`/admin/finance/payments?${query}`);
  const exportQuery = new URLSearchParams(filters);

  return (
    <>
      <PageHeader
        title="Payments"
        description="Online payments, and cash or bank transfers recorded by teachers. Refund paid ones here."
        actions={
          <a href={`/api/v1/admin/finance/payments/export?${exportQuery}`} className={buttonClass("secondary")}>
            Export (Excel)
          </a>
        }
      />
      <form action="/admin/payments" className="grid gap-2 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-5">
        <Input name="q" defaultValue={filters.q ?? ""} placeholder="Student or teacher" aria-label="Student or teacher" />
        <Select name="status" defaultValue={filters.status ?? ""} aria-label="Status">
          <option value="">Any status</option>
          <option value="paid">Paid</option>
          <option value="partially_refunded">Partly refunded</option>
          <option value="refunded">Refunded</option>
          <option value="failed">Failed</option>
          <option value="created">Not completed</option>
        </Select>
        <Select name="channel" defaultValue={filters.channel ?? ""} aria-label="Channel">
          <option value="">Online and offline</option>
          <option value="online">Online</option>
          <option value="offline">Paid to the teacher</option>
        </Select>
        <Input type="month" name="month" defaultValue={filters.month ?? ""} aria-label="Month" />
        <button type="submit" className={buttonClass("primary")}>
          Filter
        </button>
      </form>
      <AdminPaymentList payments={payments.items} />
      <Pagination page={page} pageSize={25} total={payments.total} basePath="/admin/payments" params={filters} />
    </>
  );
}
