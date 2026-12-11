import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { SiteHeader } from "@/components/layout/site-header";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "TutorNest", template: "%s Â· TutorNest" },
  description: "Find verified tuition teachers, book classes and take online tests.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-slate-50 text-slate-900 antialiased">
        <SiteHeader />
        <main className="flex-1">{children}</main>
        <footer className="mt-16 border-t border-slate-200 bg-white">
          <div className="mx-auto flex max-w-6xl flex-wrap gap-x-6 gap-y-2 px-4 py-6 text-sm text-slate-600">
            <span>© TutorNest</span>
            <Link href="/verify-certificate" className="hover:text-slate-900">
              Verify a certificate
            </Link>
            <Link href="/privacy" className="hover:text-slate-900">
              Privacy policy
            </Link>
            <Link href="/terms" className="hover:text-slate-900">
              Terms of use
            </Link>
          </div>
        </footer>
      </body>
    </html>
  );
}
