import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { Input } from "@/components/ui/field";

const STEPS = [
  { title: "Search", text: "Filter verified teachers by subject, city, mode, fee and rating." },
  { title: "Book", text: "Send a request. Contact details are shared once the teacher accepts." },
  { title: "Learn", text: "Attend classes, take online tests and track your progress." },
];

export default function HomePage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-16">
      <section className="max-w-2xl space-y-6">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
          Find a verified tutor near you, or online.
        </h1>
        <p className="text-lg text-slate-600">
          Every teacher on TutorNest is checked by our team before students can book them.
        </p>
        <form action="/tutors" className="flex flex-col gap-2 sm:flex-row">
          <Input name="subject" placeholder="Subject, e.g. Maths" aria-label="Subject" />
          <Input name="city" placeholder="City" aria-label="City" />
          <button type="submit" className={buttonClass("primary", "shrink-0")}>
            Search tutors
          </button>
        </form>
      </section>

      <section className="mt-16 grid gap-6 sm:grid-cols-3">
        {STEPS.map((step, i) => (
          <div key={step.title} className="rounded-xl border border-slate-200 bg-white p-6">
            <p className="text-sm font-semibold text-brand-700">Step {i + 1}</p>
            <h2 className="mt-1 text-lg font-semibold">{step.title}</h2>
            <p className="mt-2 text-sm text-slate-600">{step.text}</p>
          </div>
        ))}
      </section>

      <section className="mt-16 rounded-2xl bg-brand-700 p-8 text-white sm:flex sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Teach on TutorNest</h2>
          <p className="mt-1 text-brand-100">Create a profile, get verified and start receiving requests.</p>
        </div>
        <Link href="/become-a-tutor" className={buttonClass("secondary", "mt-4 sm:mt-0")}>
          Become a tutor
        </Link>
      </section>
    </div>
  );
}
