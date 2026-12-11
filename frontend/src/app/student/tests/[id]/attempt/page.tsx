import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";

import { ExamScreen } from "@/components/exams/exam-screen";
import { loadOverview } from "@/components/exams/load";
import { serverApi } from "@/lib/api/server";
import type { AttemptState } from "@/types/exams";

export const metadata: Metadata = { title: "Test in progress" };

type Props = { params: Promise<{ id: string }> };

export default async function AttemptPage({ params }: Props) {
  const { id } = await params;
  const test = await loadOverview(id);
  if (!test) notFound();
  if (test.in_progress_attempt_id === null) redirect(`/student/tests/${test.id}`);
  const state = await serverApi<AttemptState>(`/exams/attempts/${test.in_progress_attempt_id}`);
  if (state.status !== "in_progress") redirect(`/student/tests/${test.id}/result`);
  return <ExamScreen initial={state} />;
}
