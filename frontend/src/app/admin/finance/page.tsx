import type { Metadata } from "next";
import Link from "next/link";

import { FeeBadge } from "@/components/fees/fee-badge";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { Card, PageHeader, StatCard } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { serverApi } from "@/lib/api/server";
import { formatDay, formatINR } from "@/lib/format";
import type { Page } from "@/types/api";
import type { FeeDue, FinanceSummary } from "@/types/payments";

export const metadata: Metadata = { title: "Finance dashboard" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminFinancePage({ searchParams }: Props) {
  const raw = await searchParams;
  const month = typeof raw.month === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(raw.month) ? raw.month : "";
  const query = month ? `?month=${month}` : "";
  const [summary, overdue] = await Promise.all([
    serverApi<FinanceSummary>(`/admin/finance/summary${query}`),
    serverApi<Page<FeeDue>>(`/admin/finance/dues?status=overdue&page_size=10${month ? `&month=${month}` : ""}`),
  ]);

  return (
    <>
      <PageHeader
        title="Finance dashboard"
        description={month ? `Payments, refunds and payouts made in ${month}.` : "All time."}
        actions={
          <a href={`/api/v1/admin/finance/payments/export${query}`} className={buttonClass("secondary")}>
            Export payments (Excel)
          </a>
        }
      />
      <form action="/admin/finance" className="flex flex-wrap items-end gap-2">
        <label className="text-sm">
          <span className="block text-slate-600">Month</span>
          <Input type="month" name="month" defaultValue={month} />
        </label>
        <button type="submit" className={buttonClass("secondary")}>
          Show
        </button>
        {month && (
          <Link href="/admin/finance" className={buttonClass("ghost")}>
            All time
          </Link>
        )}
      </form>

      {summary.refunds_to_review > 0 && (
        <Alert tone="warning">
          {summary.refunds_to_review} refund request(s) need a decision.{" "}
          <Link href="/admin/refunds" className="font-medium underline">
            Review refunds
          </Link>
        </Alert>
      )}
      {summary.bank_details_to_verify > 0 && (
        <Alert tone="info">
          {summary.bank_details_to_verify} teacher(s) are waiting for bank details verification.{" "}
          <Link href="/admin/payouts" className="font-medium underline">
            Verify
          </Link>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total revenue (after refunds)" value={formatINR(summary.total_revenue)} />
        <StatCard label="Commission earned" value={formatINR(summary.commission_earned)} />
        <StatCard label="Pending dues" value={formatINR(summary.pending_dues)} />
        <StatCard label={`Overdue (${summary.overdue_count})`} value={formatINR(summary.overdue_amount)} />
        <StatCard label="Paid online" value={formatINR(summary.online_revenue)} />
        <StatCard label="Paid to teachers directly" value={formatINR(summary.offline_revenue)} />
        <StatCard label="Refunded" value={formatINR(summary.refunded)} />
        <StatCard label="Paid out to teachers" value={formatINR(summary.paid_out)} />
      </div>

      <Card className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Overdue fees</h2>
          <Link href="/admin/payments" className="text-sm text-brand-700 underline">
            All payments
          </Link>
        </div>
        {overdue.items.length === 0 ? (
          <p className="text-sm text-slate-600">No overdue fees.</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {overdue.items.map((due) => (
              <li key={due.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <span className="font-medium">{due.student_name}</span> · {due.description} · {due.teacher_name}
                </span>
                <span className="flex items-center gap-3">
                  {formatINR(due.total)} · due {formatDay(due.due_date)}
                  <FeeBadge status={due.status} />
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
