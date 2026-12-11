import type { Metadata } from "next";

import { EvaluationList } from "@/components/exams/evaluation-list";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { EvaluationItem } from "@/types/exams";

export const metadata: Metadata = { title: "Pending evaluation" };

export default async function EvaluationsPage() {
  const items = await serverApi<EvaluationItem[]>("/exams/evaluations");
  return (
    <>
      <PageHeader
        title="Pending evaluation"
        description="Short, long and file answers waiting for your marks, oldest first."
      />
      <EvaluationList items={items} />
    </>
  );
}
