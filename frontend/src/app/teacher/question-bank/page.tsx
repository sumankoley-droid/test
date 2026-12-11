import type { Metadata } from "next";
import Link from "next/link";

import { QuestionBank } from "@/components/exams/question-bank";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import { QUESTION_TYPE_LABEL, type Question, type QuestionFacets, type QuestionType } from "@/types/exams";

export const metadata: Metadata = { title: "Question bank" };

const FILTERS = ["subject", "chapter", "type", "q"] as const;
const PAGE_SIZE = 20;

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function QuestionBankPage({ searchParams }: Props) {
  const raw = await searchParams;
  const filters: Record<string, string> = {};
  for (const key of FILTERS) {
    const value = raw[key];
    if (typeof value === "string" && value.trim()) filters[key] = value.trim();
  }
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ ...filters, page: String(page), page_size: String(PAGE_SIZE) });
  const facetQuery = filters.subject ? `?${new URLSearchParams({ subject: filters.subject })}` : "";
  const [questions, facets] = await Promise.all([
    serverApi<Page<Question>>(`/questions?${query}`),
    serverApi<QuestionFacets>(`/questions/facets${facetQuery}`),
  ]);

  return (
    <>
      <PageHeader
        title="Question bank"
        description={`${questions.total} question${questions.total === 1 ? "" : "s"}, saved by subject and chapter for reuse.`}
        actions={
          <Link href="/teacher/question-bank/upload" className={buttonClass("secondary")}>
            Bulk upload
          </Link>
        }
      />
      <form action="/teacher/question-bank" className="grid gap-2 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-5">
        <Select name="subject" defaultValue={filters.subject ?? ""} aria-label="Subject">
          <option value="">All subjects</option>
          {facets.subjects.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </Select>
        <Select name="chapter" defaultValue={filters.chapter ?? ""} aria-label="Chapter">
          <option value="">All chapters</option>
          {facets.chapters.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </Select>
        <Select name="type" defaultValue={filters.type ?? ""} aria-label="Type">
          <option value="">All types</option>
          {(Object.keys(QUESTION_TYPE_LABEL) as QuestionType[]).map((t) => (
            <option key={t} value={t}>
              {QUESTION_TYPE_LABEL[t]}
            </option>
          ))}
        </Select>
        <Input name="q" placeholder="Search text" defaultValue={filters.q} aria-label="Search" />
        <button type="submit" className={buttonClass("primary")}>
          Filter
        </button>
      </form>
      <QuestionBank questions={questions.items} defaultSubject={filters.subject} />
      <Pagination page={page} pageSize={PAGE_SIZE} total={questions.total} basePath="/teacher/question-bank" params={filters} />
    </>
  );
}
