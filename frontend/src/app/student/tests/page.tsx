import type { Metadata } from "next";

import { StudentTestCards } from "@/components/exams/student-test-cards";
import { PageHeader } from "@/components/ui/card";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { StudentExamCard } from "@/types/exams";

export const metadata: Metadata = { title: "My tests" };

const TABS = [
  { value: "available", label: "Available now" },
  { value: "upcoming", label: "Upcoming" },
  { value: "completed", label: "Completed" },
];
const EMPTY: Record<string, string> = {
  available: "No test is open right now",
  upcoming: "No upcoming tests",
  completed: "No completed tests yet",
};

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function MyTestsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const tab = TABS.some((t) => t.value === raw.tab) ? String(raw.tab) : "available";
  const tests = await serverApi<StudentExamCard[]>(`/exams/mine?tab=${tab}`);
  return (
    <>
      <PageHeader title="My tests" description="Tests your teachers have assigned to you." />
      <LinkTabs basePath="/student/tests" current={tab} options={TABS} param="tab" />
      <StudentTestCards tests={tests} empty={EMPTY[tab]} />
    </>
  );
}
