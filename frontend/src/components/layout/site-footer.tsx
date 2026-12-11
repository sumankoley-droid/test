"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Logo } from "@/components/ui/logo";

const COLUMNS = [
  {
    title: "Students and parents",
    links: [
      { href: "/tutors", label: "Find a tutor" },
      { href: "/register", label: "Create an account" },
      { href: "/verify-certificate", label: "Verify a certificate" },
    ],
  },
  {
    title: "Teachers",
    links: [
      { href: "/become-a-tutor", label: "Become a tutor" },
      { href: "/login", label: "Log in" },
    ],
  },
  {
    title: "TutorNest",
    links: [
      { href: "/privacy", label: "Privacy policy" },
      { href: "/terms", label: "Terms of use" },
    ],
  },
];

/** Shown on public pages; the dashboards have their own navigation. */
export function SiteFooter() {
  const pathname = usePathname();
  if (/^\/(student|teacher|admin)(\/|$)/.test(pathname)) return null;

  return (
    <footer className="mt-24 border-t border-slate-200 bg-white">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.5fr_1fr_1fr_1fr]">
        <div>
          <Logo />
          <p className="mt-4 max-w-xs text-sm text-slate-600">
            Verified tutors for school subjects, at home or online, with classes, tests, attendance and fees in one
            place.
          </p>
        </div>
        {COLUMNS.map((column) => (
          <div key={column.title}>
            <p className="text-sm font-semibold text-slate-900">{column.title}</p>
            <ul className="mt-3 space-y-2 text-sm">
              {column.links.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-slate-600 hover:text-brand-700">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-slate-100">
        <p className="mx-auto max-w-7xl px-4 py-5 text-xs text-slate-500 sm:px-6">
          © {new Date().getFullYear()} TutorNest
        </p>
      </div>
    </footer>
  );
}
