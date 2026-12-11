import { ChevronLeft, GraduationCap, House, MapPin, Monitor, Star } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BookingForm } from "@/components/tutors/booking-form";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { buttonClass } from "@/components/ui/button";
import { VerifiedStamp } from "@/components/ui/stamp";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { getCurrentUser } from "@/lib/auth";
import { MODE_LABEL } from "@/lib/constants";
import { formatDate, formatINR } from "@/lib/format";
import type { Page, Review, TeacherPublic } from "@/types/api";

type Props = { params: Promise<{ id: string }> };

async function loadTutor(id: string): Promise<TeacherPublic | null> {
  if (!/^\d+$/.test(id)) return null;
  try {
    return await serverApi<TeacherPublic>(`/teachers/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const tutor = await loadTutor((await params).id);
  return { title: tutor ? `${tutor.name}, ${tutor.subjects.join(", ")} tutor` : "Tutor not found" };
}

function Stars({ rating }: { rating: number }) {
  return (
    <span className="inline-flex" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          className={`size-4 ${n <= rating ? "fill-amber-400 text-amber-400" : "text-slate-300"}`}
          aria-hidden="true"
        />
      ))}
    </span>
  );
}

export default async function TutorProfilePage({ params }: Props) {
  const { id } = await params;
  const tutor = await loadTutor(id);
  if (!tutor) notFound();

  const [reviews, user] = await Promise.all([
    serverApi<Page<Review>>(`/reviews?teacher_id=${tutor.id}&page_size=10`),
    getCurrentUser(),
  ]);
  const place = [tutor.area, tutor.city].filter(Boolean).join(", ");
  const ModeIcon = tutor.mode === "offline" ? House : Monitor;
  const fees = [
    { label: "Monthly", value: tutor.monthly_fee, unit: "a month" },
    { label: "Short course", value: tutor.one_time_fee, unit: "once" },
    { label: "Per class", value: tutor.per_class_fee, unit: "a class" },
  ].filter((fee) => fee.value !== null);

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <Link href="/tutors" className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-brand-700">
        <ChevronLeft className="size-4" aria-hidden="true" />
        All tutors
      </Link>

      <div className="mt-4 grid gap-8 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-8">
          <section className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8">
            <div className="flex flex-wrap items-start gap-5">
              <Avatar name={tutor.name} size="xl" />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-3">
                  <h1 className="text-[1.75rem] font-semibold leading-tight">{tutor.name}</h1>
                  <VerifiedStamp size="md" />
                </div>
                {tutor.qualification && <p className="mt-1 text-slate-600">{tutor.qualification}</p>}
                <ul className="mt-4 flex flex-wrap gap-1.5" aria-label="Subjects">
                  {tutor.subjects.map((subject) => (
                    <li key={subject} className="rounded-md bg-brand-50 px-2.5 py-1 text-sm font-medium text-brand-700">
                      {subject}
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <dl className="mt-7 grid gap-5 border-t border-slate-100 pt-6 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="flex items-center gap-1.5 text-sm text-slate-500">
                  <GraduationCap className="size-4" aria-hidden="true" /> Experience
                </dt>
                <dd className="mt-1 font-medium">{tutor.experience_years ?? 0} years</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1.5 text-sm text-slate-500">
                  <ModeIcon className="size-4" aria-hidden="true" /> Classes
                </dt>
                <dd className="mt-1 font-medium">{tutor.mode ? MODE_LABEL[tutor.mode] : "Not set"}</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1.5 text-sm text-slate-500">
                  <MapPin className="size-4" aria-hidden="true" /> Location
                </dt>
                <dd className="mt-1 font-medium">{place || "Not set"}</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1.5 text-sm text-slate-500">
                  <Star className="size-4" aria-hidden="true" /> Rating
                </dt>
                <dd className="mt-1 font-medium">
                  {tutor.rating_count > 0
                    ? `${Number(tutor.rating_avg).toFixed(1)} (${tutor.rating_count} review${tutor.rating_count === 1 ? "" : "s"})`
                    : "No reviews yet"}
                </dd>
              </div>
            </dl>

            {tutor.classes.length > 0 && (
              <p className="mt-5 text-sm text-slate-600">
                <span className="font-medium text-slate-800">Teaches:</span> {tutor.classes.join(", ")}
              </p>
            )}
          </section>

          {tutor.bio && (
            <section>
              <h2 className="text-lg font-semibold">About {tutor.name.split(" ")[0]}</h2>
              <p className="mt-3 max-w-[68ch] whitespace-pre-line leading-7 text-slate-700">{tutor.bio}</p>
            </section>
          )}

          <section>
            <h2 className="text-lg font-semibold">Reviews</h2>
            {reviews.items.length === 0 ? (
              <p className="mt-3 text-slate-600">No reviews yet. Students can review after their tuition is completed.</p>
            ) : (
              <ul className="mt-3 divide-y divide-slate-200 border-y border-slate-200">
                {reviews.items.map((review) => (
                  <li key={review.id} className="py-4">
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <Stars rating={review.rating} />
                      <span className="text-sm font-medium text-slate-800">{review.student_name}</span>
                      <span className="text-sm text-slate-500">{formatDate(review.created_at)}</span>
                    </div>
                    {review.comment && <p className="mt-2 max-w-[68ch] text-slate-700">{review.comment}</p>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <aside>
          <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 lg:sticky lg:top-24">
            <div>
              <h2 className="text-lg font-semibold">Book a tuition</h2>
              <dl className="mt-3 space-y-1.5">
                {fees.map((fee) => (
                  <div key={fee.label} className="flex items-baseline justify-between gap-3">
                    <dt className="text-sm text-slate-600">{fee.label}</dt>
                    <dd>
                      <span className="text-lg font-semibold tabular-nums">{formatINR(fee.value)}</span>{" "}
                      <span className="text-sm text-slate-500">{fee.unit}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
            <div className="border-t border-slate-100 pt-5">
              {user?.role === "student" ? (
                <BookingForm tutor={tutor} />
              ) : user ? (
                <Alert tone="info">Only student accounts can book a tutor.</Alert>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-slate-600">
                    Log in as a student to send a booking request. {tutor.name.split(" ")[0]} will accept or decline
                    it, and you are notified either way.
                  </p>
                  <Link href={`/login?next=/tutors/${tutor.id}`} className={buttonClass("primary", "w-full", "lg")}>
                    Log in to book
                  </Link>
                  <Link href="/register" className={buttonClass("ghost", "w-full")}>
                    Create a student account
                  </Link>
                </div>
              )}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
