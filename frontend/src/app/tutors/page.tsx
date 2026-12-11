import type { Metadata } from "next";

import { TutorCard } from "@/components/tutors/tutor-card";
import { buttonClass } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page, TeacherPublic } from "@/types/api";

export const metadata: Metadata = { title: "Find tutors" };

const FILTERS = ["subject", "city", "mode", "max_fee", "min_rating", "q", "sort"] as const;
const PAGE_SIZE = 12;

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TutorsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const filters: Record<string, string> = {};
  for (const key of FILTERS) {
    const value = raw[key];
    if (typeof value === "string" && value.trim()) filters[key] = value.trim();
  }
  const page = Math.max(1, Number(raw.page) || 1);
  const query = new URLSearchParams({ ...filters, page: String(page), page_size: String(PAGE_SIZE) });
  const results = await serverApi<Page<TeacherPublic>>(`/teachers?${query}`);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8">
      <PageHeader title="Find tutors" description={`${results.total} verified teachers match your search`} />

      <form action="/tutors" className="grid gap-2 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3 lg:grid-cols-7">
        <Input name="subject" placeholder="Subject" defaultValue={filters.subject} aria-label="Subject" />
        <Input name="city" placeholder="City" defaultValue={filters.city} aria-label="City" />
        <Select name="mode" defaultValue={filters.mode ?? ""} aria-label="Mode">
          <option value="">Any mode</option>
          <option value="online">Online</option>
          <option value="offline">Home tuition</option>
        </Select>
        <Input name="max_fee" type="number" min={0} placeholder="Max fee ₹" defaultValue={filters.max_fee} aria-label="Maximum monthly fee" />
        <Select name="min_rating" defaultValue={filters.min_rating ?? ""} aria-label="Minimum rating">
          <option value="">Any rating</option>
          <option value="4">4★ and up</option>
          <option value="3">3★ and up</option>
        </Select>
        <Select name="sort" defaultValue={filters.sort ?? "rating"} aria-label="Sort by">
          <option value="rating">Top rated</option>
          <option value="fee_low">Fee: low to high</option>
          <option value="fee_high">Fee: high to low</option>
          <option value="newest">Newest</option>
        </Select>
        <button type="submit" className={buttonClass("primary")}>
          Search
        </button>
      </form>

      {results.items.length === 0 ? (
        <EmptyState title="No tutors match these filters">Try another subject or city.</EmptyState>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {results.items.map((tutor) => (
            <TutorCard key={tutor.id} tutor={tutor} />
          ))}
        </div>
      )}
      <Pagination page={page} pageSize={PAGE_SIZE} total={results.total} basePath="/tutors" params={filters} />
    </div>
  );
}
