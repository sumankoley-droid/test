import Link from "next/link";

import { MODE_LABEL } from "@/lib/constants";
import { formatINR, formatRating } from "@/lib/format";
import type { TeacherPublic } from "@/types/api";

export function TutorCard({ tutor }: { tutor: TeacherPublic }) {
  return (
    <Link
      href={`/tutors/${tutor.id}`}
      className="block rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold">{tutor.name}</h3>
          <p className="truncate text-sm text-slate-600">{tutor.subjects.join(", ")}</p>
        </div>
        <p className="shrink-0 text-right font-semibold">
          {formatINR(tutor.monthly_fee)}
          <span className="block text-xs font-normal text-slate-500">per month</span>
        </p>
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
        <span>{[tutor.area, tutor.city].filter(Boolean).join(", ")}</span>
        {tutor.mode && <span>{MODE_LABEL[tutor.mode]}</span>}
        <span>{tutor.experience_years ?? 0} yrs experience</span>
        <span>{formatRating(tutor.rating_avg, tutor.rating_count)}</span>
      </div>
    </Link>
  );
}
