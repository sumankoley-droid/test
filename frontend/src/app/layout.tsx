import type { Metadata } from "next";
import { Kalam, Lexend } from "next/font/google";
import type { ReactNode } from "react";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";

import "./globals.css";

// Lexend was designed for reading fluency: the face for everything, from headlines to tables.
const lexend = Lexend({ subsets: ["latin"], display: "swap", variable: "--font-lexend" });
// Kalam (a handwriting face from the Indian Type Foundry) appears only in margin notes.
const kalam = Kalam({ subsets: ["latin"], weight: ["400"], display: "swap", variable: "--font-kalam" });

export const metadata: Metadata = {
  title: { default: "TutorNest", template: "%s · TutorNest" },
  description: "Find verified tuition teachers, book classes and take online tests.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${lexend.variable} ${kalam.variable}`}>
      <body className="flex min-h-screen flex-col font-sans antialiased">
        <a
          href="#main"
          className="sr-only z-50 rounded-md bg-white px-4 py-2 text-sm font-medium text-brand-700 shadow focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main id="main" className="flex-1">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
