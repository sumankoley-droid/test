import { Check } from "lucide-react";
import type { ReactNode } from "react";

/** Sign-in pages: what the account is for on a chalkboard panel, and the form beside it. */
export function AuthShell({
  title,
  subtitle,
  board,
  children,
  footer,
}: {
  title: string;
  subtitle?: string;
  board: { heading: string; points: string[]; steps?: boolean };
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="mx-auto grid max-w-7xl gap-10 px-4 py-10 sm:px-6 lg:grid-cols-2 lg:items-start lg:gap-16 lg:py-16">
      <aside className="hidden rounded-2xl bg-board p-12 text-chalk lg:block">
        <div>
          <h2 className="max-w-sm text-[1.75rem] font-semibold leading-snug text-white">{board.heading}</h2>
          <ol className="mt-10 space-y-5">
            {board.points.map((point, index) => (
              <li key={point} className="flex gap-4">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-full border border-chalk/40 text-sm text-chalk">
                  {board.steps ? index + 1 : <Check className="size-4" aria-hidden="true" />}
                </span>
                <span className="pt-0.5 leading-6 text-chalk/90">{point}</span>
              </li>
            ))}
          </ol>
        </div>
        <p className="mt-12 border-t border-chalk/15 pt-6 text-sm text-chalk/65">
          Every teacher on TutorNest is checked by our team before students can find them.
        </p>
      </aside>

      <div className="flex justify-center lg:justify-start lg:pt-6">
        <div className="w-full max-w-md">
          <h1 className="text-[1.75rem] font-semibold leading-tight">{title}</h1>
          {subtitle && <p className="mt-2 text-slate-600">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t border-slate-200 pt-6 text-sm text-slate-600">{footer}</div>}
        </div>
      </div>
    </div>
  );
}
