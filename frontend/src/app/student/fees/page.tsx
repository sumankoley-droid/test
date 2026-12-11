import type { Metadata } from "next";
import Link from "next/link";

import { StudentDueList } from "@/components/fees/student-due-list";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { PageHeader, StatCard } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { formatINR } from "@/lib/format";
import type { Page } from "@/types/api";
import type { FeeDue, PaymentConfig } from "@/types/payments";

export const metadata: Metadata = { title: "My fees" };

export default async function StudentFeesPage() {
  const [dues, config] = await Promise.all([
    serverApi<Page<FeeDue>>("/fees/dues?page_size=100"),
    serverApi<PaymentConfig>("/fees/config"),
  ]);
  const open = dues.items.filter((due) => due.status !== "paid");
  const outstanding = open.reduce((sum, due) => sum + Number(due.total), 0);
  const overdue = open.filter((due) => due.status === "overdue").length;

  return (
    <>
      <PageHeader
        title="My fees"
        description="Fees for your tuitions. Pay online, or pay your teacher directly and they record it."
        actions={
          <Link href="/student/payments" className={buttonClass("secondary")}>
            Payment history
          </Link>
        }
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="To pay" value={formatINR(outstanding)} />
        <StatCard label="Overdue fees" value={overdue} />
        <StatCard label="Paid fees" value={dues.items.length - open.length} />
      </div>
      {config.gateway === "none" && open.length > 0 && (
        <Alert tone="info">Online payment is not available right now. Pay your teacher directly; they will record it.</Alert>
      )}
      {overdue > 0 && (
        <Alert tone="warning">
          Some fees are overdue. Please pay them; overdue fees can block classes and tests.
        </Alert>
      )}
      <StudentDueList dues={dues.items} config={config} />
    </>
  );
}
