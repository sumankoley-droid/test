import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BookingForm } from "@/components/tutors/booking-form";
import { Alert } from "@/components/ui/alert";
import { buttonClass } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { getCurrentUser } from "@/lib/auth";
import { MODE_LABEL } from "@/lib/constants";
import { formatDate, formatINR, formatRating } from "@/lib/format";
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

export default async function TutorProfilePage({ params }: Props) {
  const { id } = await params;
  const tutor = await loadTutor(id);
  if (!tutor) notFound();

  const [reviews, user] = await Promise.all([
    serverApi<Page<Review>>(`/reviews?teacher_id=${tutor.id}&page_size=10`),
    getCurrentUser(),
  ]);

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-8 lg:grid-cols-[1fr_380px]">
      <div className="space-y-6">
        <Card className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold">{tutor.name}</h1>
              <p className="text-slate-600">{tutor.subjects.join(", ")}</p>
              <p className="mt-1 text-sm text-slate-500">{formatRating(tutor.rating_avg, tutor.rating_count)}</p>
            </div>
            <p className="text-right text-2xl font-semibold">
              {formatINR(tutor.monthly_fee)}
              <span className="block text-sm font-normal text-slate-500">per month</span>
            </p>
          </div>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs text-slate-500">Qualification</dt>
              <dd>{tutor.qualification}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Experience</dt>
              <dd>{tutor.experience_years} years</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Classes or boards</dt>
              <dd>{tutor.classes.join(", ") || "—"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Mode and location</dt>
              <dd>
                {tutor.mode ? MODE_LABEL[tutor.mode] : "—"} · {[tutor.area, tutor.city].filter(Boolean).join(", ")}
              </dd>
            </div>
          </dl>
          {tutor.bio && <p className="whitespace-pre-line text-slate-700">{tutor.bio}</p>}
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">Reviews</h2>
          {reviews.items.length === 0 ? (
            <p className="text-sm text-slate-600">No reviews yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {reviews.items.map((review) => (
                <li key={review.id} className="py-3">
                  <p className="text-sm font-medium">
                    {"★".repeat(review.rating)}
                    <span className="text-slate-300">{"★".repeat(5 - review.rating)}</span>
                    <span className="ml-2 font-normal text-slate-600">
                      {review.student_name} · {formatDate(review.created_at)}
                    </span>
                  </p>
                  {review.comment && <p className="mt-1 text-sm text-slate-700">{review.comment}</p>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <aside>
        <Card className="space-y-4 lg:sticky lg:top-6">
          <h2 className="text-lg font-semibold">Book a tuition</h2>
          {user?.role === "student" ? (
            <BookingForm tutor={tutor} />
          ) : user ? (
            <Alert tone="info">Only student accounts can book a tutor.</Alert>
          ) : (
            <>
              <p className="text-sm text-slate-600">Log in as a student to send a booking request.</p>
              <Link href={`/login?next=/tutors/${tutor.id}`} className={buttonClass("primary", "w-full")}>
                Log in to book
              </Link>
            </>
          )}
        </Card>
      </aside>
    </div>
  );
}
