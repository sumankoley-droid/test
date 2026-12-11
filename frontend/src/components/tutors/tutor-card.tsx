import { GraduationCap, House, MapPin, Monitor, Star } from "lucide-react";
import Link from "next/link";

import { Avatar } from "@/components/ui/avatar";
import { VerifiedStamp } from "@/components/ui/stamp";
import { MODE_LABEL } from "@/lib/constants";
import { formatINR } from "@/lib/format";
import type { TeacherPublic } from "@/types/api";

export function TutorCard({ tutor }: { tutor: TeacherPublic }) {
  const place = [tutor.area, tutor.city].filter(Boolean).join(", ");
  const ModeIcon = tutor.mode === "offline" ? House : Monitor;
  return (
    <Link
      href={`/tutors/${tutor.id}`}
      className="group flex flex-col rounded-xl border border-slate-200 bg-white p-5 transition-colors hover:border-brand-300"
    >
      <div className="flex items-start gap-3.5">
        <Avatar name={tutor.name} size="lg" />
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-semibold text-slate-900 group-hover:text-brand-700">{tutor.name}</h3>
          <p className="mt-0.5 truncate text-sm text-slate-600">{tutor.qualification ?? "Tutor"}</p>
        </div>
        <VerifiedStamp />
      </div>

      <ul className="mt-4 flex flex-wrap gap-1.5" aria-label="Subjects">
        {tutor.subjects.slice(0, 4).map((subject) => (
          <li key={subject} className="rounded-md bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700">
            {subject}
          </li>
        ))}
        {tutor.subjects.length > 4 && (
          <li className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600">+{tutor.subjects.length - 4}</li>
        )}
      </ul>

      <dl className="mt-4 grid grid-cols-2 gap-x-3 gap-y-2 text-sm text-slate-600">
        {place && (
          <div className="col-span-2 flex items-center gap-2">
            <MapPin className="size-4 shrink-0 text-slate-400" aria-hidden="true" />
            <dt className="sr-only">Location</dt>
            <dd className="truncate">{place}</dd>
          </div>
        )}
        {tutor.mode && (
          <div className="flex items-center gap-2">
            <ModeIcon className="size-4 shrink-0 text-slate-400" aria-hidden="true" />
            <dt className="sr-only">Mode</dt>
            <dd>{MODE_LABEL[tutor.mode]}</dd>
          </div>
        )}
        <div className="flex items-center gap-2">
          <GraduationCap className="size-4 shrink-0 text-slate-400" aria-hidden="true" />
          <dt className="sr-only">Experience</dt>
          <dd>{tutor.experience_years ?? 0} years</dd>
        </div>
        <div className="col-span-2 flex items-center gap-2">
          <Star
            className={`size-4 shrink-0 ${tutor.rating_count > 0 ? "fill-amber-400 text-amber-400" : "text-slate-300"}`}
            aria-hidden="true"
          />
          <dt className="sr-only">Rating</dt>
          <dd>
            {tutor.rating_count > 0
              ? `${Number(tutor.rating_avg).toFixed(1)} from ${tutor.rating_count} review${tutor.rating_count === 1 ? "" : "s"}`
              : "No reviews yet"}
          </dd>
        </div>
      </dl>

      <div className="grow" aria-hidden="true" />
      <div className="mt-5 flex items-end justify-between gap-3 border-t border-slate-100 pt-4">
        <p className="leading-tight">
          <span className="text-xl font-semibold text-slate-900 tabular-nums">{formatINR(tutor.monthly_fee)}</span>
          <span className="text-sm text-slate-500"> a month</span>
        </p>
        <span className="text-sm font-medium text-brand-700">View profile</span>
      </div>
    </Link>
  );
}
