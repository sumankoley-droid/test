import { Search } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Avatar } from "@/components/ui/avatar";
import { buttonClass } from "@/components/ui/button";
import { Logo } from "@/components/ui/logo";
import { getCurrentUser } from "@/lib/auth";
import { ROLE_HOME } from "@/lib/constants";

import { LogoutButton } from "./logout-button";

const ROLE_LABEL = { student: "Student", teacher: "Teacher", admin: "Admin" } as const;

function NavLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="rounded-md px-3 py-2 text-slate-600 transition-colors hover:bg-slate-900/5 hover:text-slate-900">
      {children}
    </Link>
  );
}

export async function SiteHeader() {
  const user = await getCurrentUser().catch(() => null);
  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6">
        <Logo />
        <nav className="ml-4 hidden items-center gap-0.5 text-sm md:flex" aria-label="Main">
          <NavLink href="/tutors">Find tutors</NavLink>
          {!user && <NavLink href="/become-a-tutor">Teach on TutorNest</NavLink>}
          <NavLink href="/verify-certificate">Verify a certificate</NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <Link href="/tutors" aria-label="Find tutors" className={buttonClass("ghost", "px-2.5 md:hidden")}>
            <Search className="size-[1.125rem]" aria-hidden="true" />
          </Link>
          {user ? (
            <>
              <Link
                href={ROLE_HOME[user.role]}
                className="flex items-center gap-2.5 rounded-lg py-1 pl-1 pr-2 transition-colors hover:bg-slate-900/5"
              >
                <Avatar name={user.name} size="sm" />
                <span className="hidden text-left leading-tight sm:block">
                  <span className="block max-w-[11rem] truncate text-sm font-medium text-slate-900">{user.name}</span>
                  <span className="block text-xs text-slate-500">{ROLE_LABEL[user.role]} dashboard</span>
                </span>
              </Link>
              <LogoutButton />
            </>
          ) : (
            <>
              <Link href="/login" className={buttonClass("ghost")}>
                Log in
              </Link>
              <Link href="/register" className={buttonClass("primary")}>
                Sign up
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
