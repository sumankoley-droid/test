import Link from "next/link";

import { buttonClass } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md px-4 py-24 text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="mt-2 text-slate-600">The page you were looking for does not exist.</p>
      <Link href="/" className={buttonClass("primary", "mt-6")}>
        Go home
      </Link>
    </div>
  );
}
