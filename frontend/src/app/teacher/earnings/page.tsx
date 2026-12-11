import type { Metadata } from "next";
import Link from "next/link";

import { PaymentTable } from "@/components/fees/payment-table";
import { PayoutTable } from "@/components/fees/payout-table";
import { TeacherDueList } from "@/components/fees/teacher-due-list";
import { Alert } from "@/components/ui/alert";
import { PageHeader, StatCard } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import { formatINR } from "@/lib/format";
import type { Page } from "@/types/api";
import type { BankDetails, Earnings, FeeDue, Payment, Payout } from "@/types/payments";

export const metadata: Metadata = { title: "My earnings" };

const TABS = [
  { value: "overview", label: "Overview" },
  { value: "fees", label: "Students' fees" },
  { value: "payments", label: "Payments received" },
  { value: "payouts", label: "Payouts" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherEarningsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const tab = TABS.some((t) => t.value === raw.tab) ? String(raw.tab) : "overview";
  const page = Math.max(1, Number(raw.page) || 1);

  return (
    <>
      <PageHeader title="My earnings" description="Fees collected, platform commission and payouts to your bank account." />
      <LinkTabs basePath="/teacher/earnings" current={tab} options={TABS} param="tab" />
      {tab === "overview" && <Overview />}
      {tab === "fees" && <StudentsFees />}
      {tab === "payments" && <PaymentsReceived page={page} />}
      {tab === "payouts" && <Payouts page={page} />}
    </>
  );
}

async function Overview() {
  const [earnings, bank] = await Promise.all([
    serverApi<Earnings>("/fees/earnings"),
    serverApi<BankDetails | null>("/fees/bank-details"),
  ]);
  const pending = Number(earnings.pending_payout);
  const waiting = pending + Number(earnings.payout_in_progress);
  return (
    <div className="space-y-4">
      {(!bank || bank.verification_status !== "verified") && (
        <Alert tone="warning">
          {bank ? "Your bank details are waiting for verification." : "Add your bank details to receive payouts."}{" "}
          <Link href="/teacher/bank-details" className="font-medium underline">
            Bank details
          </Link>
        </Alert>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Fees collected" value={formatINR(earnings.gross_collected)} />
        <StatCard label={`Platform commission (${Number(earnings.commission_rate)}% now)`} value={formatINR(earnings.commission)} />
        <StatCard label="Your net earnings" value={formatINR(earnings.net_earnings)} />
        <StatCard label="Received directly (cash or transfer)" value={formatINR(earnings.offline_collected)} />
        <StatCard label="Paid out to your bank" value={formatINR(earnings.paid_out)} />
        <StatCard
          label={pending < 0 ? "Commission owed on cash payments" : "Waiting for payout"}
          value={formatINR(pending < 0 ? -pending : waiting)}
        />
      </div>
      <p className="text-sm text-slate-600">
        Online payments reach the platform first and are paid out to you after commission. Money you receive directly is
        already yours, so its commission comes off your next payout.
      </p>
    </div>
  );
}

async function StudentsFees() {
  const dues = await serverApi<Page<FeeDue>>("/fees/dues?page_size=100");
  return <TeacherDueList dues={dues.items} />;
}

async function PaymentsReceived({ page }: { page: number }) {
  const payments = await serverApi<Page<Payment>>(`/fees/payments?page=${page}&page_size=20`);
  return (
    <>
      <PaymentTable payments={payments.items} viewer="teacher" />
      <Pagination page={page} pageSize={20} total={payments.total} basePath="/teacher/earnings" params={{ tab: "payments" }} />
    </>
  );
}

async function Payouts({ page }: { page: number }) {
  const payouts = await serverApi<Page<Payout>>(`/fees/payouts?page=${page}&page_size=20`);
  return (
    <>
      <PayoutTable payouts={payouts.items} />
      <Pagination page={page} pageSize={20} total={payouts.total} basePath="/teacher/earnings" params={{ tab: "payouts" }} />
    </>
  );
}
