import type { ReactNode } from "react";

import { Alert } from "@/components/ui/alert";

/** Layout for the privacy policy and terms of use. */
export function LegalPage({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl space-y-6 px-4 py-12 text-slate-700 [&_h2]:mt-8 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-slate-900 [&_li]:ml-5 [&_li]:list-disc [&_p]:leading-7">
      <header>
        <h1 className="text-3xl font-semibold text-slate-900">{title}</h1>
        <p className="mt-1 text-sm text-slate-500">Last updated {updated}</p>
      </header>
      <Alert tone="warning">
        Draft. Replace the bracketed details and have this page reviewed for your business before launch.
      </Alert>
      {children}
    </article>
  );
}
