import {
  Award,
  BookOpen,
  CalendarCheck,
  ChartLine,
  ClipboardList,
  MapPin,
  Video,
  Wallet,
} from "lucide-react";
import Link from "next/link";

import { TutorCard } from "@/components/tutors/tutor-card";
import { buttonClass } from "@/components/ui/button";
import { serverApi } from "@/lib/api/server";
import type { Page, TeacherPublic } from "@/types/api";

const POPULAR_SUBJECTS = ["Maths", "Physics", "Chemistry", "Biology", "English"];

const STEPS = [
  {
    title: "Search",
    text: "Filter verified tutors by subject, city, home or online classes, monthly fee and rating.",
  },
  {
    title: "Book",
    text: "Send a request with your class, days and timing. Phone numbers are shared once the tutor accepts.",
  },
  {
    title: "Learn",
    text: "Join classes, take tests and pay fees from your dashboard, and keep every result and certificate.",
  },
];

const AFTER_BOOKING = [
  { icon: Video, title: "Online classes", text: "Google Meet or Zoom links, a Join button and reminders before each class." },
  { icon: ClipboardList, title: "Tests", text: "Timed online tests with instant marks, ranks and a question-by-question review." },
  { icon: CalendarCheck, title: "Attendance", text: "Marked when you join; leave requests go straight to the teacher." },
  { icon: Wallet, title: "Fees", text: "Monthly dues, UPI or card payment and a PDF receipt for every payment." },
  { icon: ChartLine, title: "Progress", text: "Scores over time and subject by subject, for students and parents." },
  { icon: Award, title: "Certificates", text: "Course and test certificates that anyone can verify by number." },
];

async function topTutors(): Promise<Page<TeacherPublic> | null> {
  try {
    return await serverApi<Page<TeacherPublic>>("/teachers?sort=rating&page_size=3");
  } catch {
    return null; // the page still works if the API is unreachable
  }
}

/** A hand-drawn arrow from the margin note towards the search box. */
function MarginArrow() {
  return (
    <svg viewBox="0 0 300 110" className="write-in mt-3 h-[110px] w-[300px] max-w-none text-margin" aria-hidden="true">
      <path
        d="M10 6c18 34 52 62 110 76s116 12 170 4"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path d="M272 74l18 12-20 8" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default async function HomePage() {
  const tutors = await topTutors();

  return (
    <>
      {/* The exercise-book page: margin note | red margin rule | the headline and search. */}
      <section className="ruled-paper border-b border-slate-200">
        <div className="mx-auto grid max-w-7xl px-4 sm:px-6 lg:grid-cols-[230px_minmax(0,1fr)]">
          <div className="hidden pr-8 pt-40 lg:block">
            <p className="write-in -rotate-2 font-hand text-[1.3rem] leading-[1.45] text-margin">
              Every tutor here sent us their certificates and ID. Our team checked them before the profile went
              live.
            </p>
            <MarginArrow />
          </div>

          <div className="margin-rule py-16 pl-6 sm:pl-10 lg:py-24 lg:pl-14">
            <h1 className="max-w-3xl text-[2.4rem] font-semibold leading-[1.08] tracking-[-0.03em] sm:text-[3.4rem]">
              Find a tutor who was checked before your first class.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">
              Search home and online tutors by subject and city. After you book, classes, tests, attendance and fees
              stay in one place.
            </p>

            <form
              action="/tutors"
              className="mt-9 max-w-2xl rounded-xl border border-slate-300/80 bg-white p-2 shadow-[0_18px_40px_-22px_rgb(27_47_114/0.45)] sm:flex sm:items-center"
            >
              <label className="flex flex-1 items-center gap-2.5 px-3 py-2">
                <BookOpen className="size-5 shrink-0 text-slate-400" aria-hidden="true" />
                <span className="sr-only">Subject</span>
                <input
                  name="subject"
                  placeholder="Subject, for example Maths"
                  className="w-full bg-transparent text-[0.9375rem] text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
              </label>
              <span className="mx-1 hidden h-7 w-px bg-slate-200 sm:block" aria-hidden="true" />
              <label className="flex flex-1 items-center gap-2.5 border-t border-slate-100 px-3 py-2 sm:border-t-0">
                <MapPin className="size-5 shrink-0 text-slate-400" aria-hidden="true" />
                <span className="sr-only">City</span>
                <input
                  name="city"
                  placeholder="City"
                  className="w-full bg-transparent text-[0.9375rem] text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
              </label>
              <button type="submit" className={buttonClass("primary", "mt-2 w-full sm:mt-0 sm:w-auto", "lg")}>
                Search tutors
              </button>
            </form>

            <p className="mt-5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500">
              <span>Popular subjects:</span>
              {POPULAR_SUBJECTS.map((subject) => (
                <Link
                  key={subject}
                  href={`/tutors?subject=${encodeURIComponent(subject)}`}
                  className="font-medium text-brand-700 underline decoration-brand-200 underline-offset-4 hover:decoration-brand-600"
                >
                  {subject}
                </Link>
              ))}
            </p>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6">
        <h2 className="text-2xl font-semibold">How TutorNest works</h2>
        <ol className="mt-10 grid gap-10 md:grid-cols-3 md:gap-8">
          {STEPS.map((step, index) => (
            <li key={step.title} className="border-t-2 border-slate-900/80 pt-5">
              <p className="text-sm font-semibold text-brand-600 tabular-nums">Step {index + 1}</p>
              <h3 className="mt-1 text-xl font-semibold">{step.title}</h3>
              <p className="mt-2 max-w-sm text-slate-600">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-y border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.4fr)]">
          <div>
            <h2 className="text-2xl font-semibold">Everything after the booking</h2>
            <p className="mt-4 max-w-md text-slate-600">
              Once a tutor accepts, the student, the teacher and the parent work from the same record: what was taught,
              what was tested, who attended and what was paid.
            </p>
          </div>
          <dl className="grid gap-x-10 sm:grid-cols-2">
            {AFTER_BOOKING.map(({ icon: Icon, title, text }) => (
              <div key={title} className="flex gap-4 border-b border-slate-100 py-5">
                <Icon className="mt-0.5 size-5 shrink-0 text-brand-600" aria-hidden="true" />
                <div>
                  <dt className="font-semibold text-slate-900">{title}</dt>
                  <dd className="mt-1 text-sm leading-6 text-slate-600">{text}</dd>
                </div>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {tutors && tutors.items.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-2xl font-semibold">Highly rated tutors</h2>
              <p className="mt-2 text-slate-600">
                {tutors.total === 1 ? "1 verified tutor" : `${tutors.total} verified tutors`} on TutorNest.
              </p>
            </div>
            <Link href="/tutors" className={buttonClass("secondary")}>
              See all tutors
            </Link>
          </div>
          <div className="mt-8 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {tutors.items.map((tutor) => (
              <TutorCard key={tutor.id} tutor={tutor} />
            ))}
          </div>
        </section>
      )}

      <section className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mt-4 rounded-2xl bg-board px-7 py-12 sm:px-12 lg:flex lg:items-center lg:justify-between lg:gap-12">
          <div>
            <h2 className="text-[1.75rem] font-semibold text-white">Teach on TutorNest</h2>
            <p className="mt-3 max-w-xl leading-7 text-chalk/80">
              Create your profile and upload your certificates. Once our team approves you, students can book you, and
              you run classes, tests and fee collection from one dashboard.
            </p>
          </div>
          <Link
            href="/become-a-tutor"
            className="mt-8 inline-flex h-12 shrink-0 items-center justify-center rounded-md bg-chalk px-6 text-[0.9375rem] font-medium text-board transition-colors hover:bg-white lg:mt-0"
          >
            Create your tutor profile
          </Link>
        </div>
      </section>
    </>
  );
}
