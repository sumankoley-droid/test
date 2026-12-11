import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/auth";
import { ROLE_HOME } from "@/lib/constants";

import { LogoutButton } from "./logout-button";

export async function SiteHeader() {
  const user = await getCurrentUser().catch(() => null);
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4">
        <Link href="/" className="text-lg font-semibold text-brand-700">
          TutorNest
        </Link>
        <nav className="flex items-center gap-1 text-sm">
          <Link href="/tutors" className={buttonClass("ghost")}>
            Find tutors
          </Link>
          {user ? (
            <>
              <Link href={ROLE_HOME[user.role]} className={buttonClass("secondary")}>
                Dashboard
              </Link>
              <LogoutButton />
            </>
          ) : (
            <>
              <Link href="/become-a-tutor" className={buttonClass("ghost", "hidden sm:inline-flex")}>
                Become a tutor
              </Link>
              <Link href="/login" className={buttonClass("secondary")}>
                Log in
              </Link>
              <Link href="/register" className={buttonClass("primary")}>
                Sign up
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
