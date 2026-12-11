import type { Metadata } from "next";
import Link from "next/link";

import { ProgressChart } from "@/components/exams/progress-chart";
import { Card, EmptyState, PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import { formatDate } from "@/lib/format";
import { formatMarks, type Progress } from "@/types/exams";

export const metadata: Metadata = { title: "My progress" };

export default async function ProgressPage() {
  const progress = await serverApi<Progress>("/exams/progress");
  if (progress.points.length === 0) {
    return (
      <>
        <PageHeader title="My progress" />
        <EmptyState title="No results yet">Your scores appear here once your tests are marked.</EmptyState>
      </>
    );
  }
  return (
    <>
      <PageHeader title="My progress" description="Your best score in each test, over time." />
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Score over time</h2>
        <ProgressChart points={progress.points} />
        <p className="text-xs text-slate-500">Green: passed. Red: not passed.</p>
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">By subject</h2>
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
            <tr>
              <th className="py-2">Subject</th>
              <th className="py-2">Tests</th>
              <th className="py-2">Average</th>
              <th className="py-2">Best</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {progress.subjects.map((s) => (
              <tr key={s.subject}>
                <td className="py-2 font-medium">{s.subject}</td>
                <td className="py-2">{s.tests}</td>
                <td className="py-2">{s.average_percentage}%</td>
                <td className="py-2">{s.best_percentage}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Tests</h2>
        <ul className="divide-y divide-slate-100 text-sm">
          {[...progress.points].reverse().map((p) => (
            <li key={p.exam_id} className="flex justify-between gap-4 py-2">
              <Link href={`/student/tests/${p.exam_id}/result`} className="text-brand-700 hover:underline">
                {p.title}
              </Link>
              <span className="text-slate-600">
                {formatMarks(p.score)} / {formatMarks(p.total_marks)} ({p.percentage}%) · {formatDate(p.date)}
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}
