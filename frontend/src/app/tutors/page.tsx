import { SearchX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { TutorCard } from "@/components/tutors/tutor-card";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/field";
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
  const filtered = Object.keys(filters).some((key) => key !== "sort");

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <h1 className="text-[1.75rem] font-semibold">Find a tutor</h1>
      <p className="mt-1.5 text-slate-600">
        {results.total === 0
          ? "No verified tutors match yet."
          : `${results.total} verified tutor${results.total === 1 ? "" : "s"}${filtered ? " match your search" : ""}.`}
      </p>

      <form action="/tutors" className="mt-6 grid gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6 lg:items-end xl:grid-cols-[repeat(6,minmax(0,1fr))_auto]">
        <Field label="Subject">
          <Input name="subject" placeholder="Any subject" defaultValue={filters.subject} />
        </Field>
        <Field label="City">
          <Input name="city" placeholder="Any city" defaultValue={filters.city} />
        </Field>
        <Field label="Classes">
          <Select name="mode" defaultValue={filters.mode ?? ""}>
            <option value="">Online or home</option>
            <option value="online">Online</option>
            <option value="offline">Home tuition</option>
          </Select>
        </Field>
        <Field label="Monthly fee up to (₹)">
          <Input name="max_fee" type="number" min={0} step={100} placeholder="Any" defaultValue={filters.max_fee} />
        </Field>
        <Field label="Rating">
          <Select name="min_rating" defaultValue={filters.min_rating ?? ""}>
            <option value="">Any rating</option>
            <option value="4">4 stars and up</option>
            <option value="3">3 stars and up</option>
          </Select>
        </Field>
        <Field label="Sort by">
          <Select name="sort" defaultValue={filters.sort ?? "rating"}>
            <option value="rating">Top rated</option>
            <option value="fee_low">Fee: low to high</option>
            <option value="fee_high">Fee: high to low</option>
            <option value="newest">Newest</option>
          </Select>
        </Field>
        <div className="flex gap-2 sm:col-span-2 sm:justify-end lg:col-span-6 xl:col-span-1">
          <button type="submit" className={buttonClass("primary", "flex-1 sm:flex-none")}>
            Search
          </button>
          {filtered && (
            <Link href="/tutors" className={buttonClass("ghost")}>
              Clear
            </Link>
          )}
        </div>
      </form>

      <div className="mt-8">
        {results.items.length === 0 ? (
          <EmptyState
            title="No tutors match these filters"
            icon={<SearchX className="size-5" aria-hidden="true" />}
            action={
              filtered ? (
                <Link href="/tutors" className={buttonClass("secondary")}>
                  Show all tutors
                </Link>
              ) : undefined
            }
          >
            Try another subject or city, or raise the fee limit.
          </EmptyState>
        ) : (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {results.items.map((tutor) => (
              <TutorCard key={tutor.id} tutor={tutor} />
            ))}
          </div>
        )}
      </div>
      <div className="mt-8">
        <Pagination page={page} pageSize={PAGE_SIZE} total={results.total} basePath="/tutors" params={filters} />
      </div>
    </div>
  );
}
