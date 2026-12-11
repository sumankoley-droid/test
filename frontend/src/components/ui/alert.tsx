import { CircleCheck, CircleExclamationPoint, Info, TriangleExclamationPoint } from "lucide-react";
import type { ReactNode } from "react";

type Tone = "error" | "success" | "info" | "warning";

const TONES: Record<Tone, { box: string; icon: typeof Info }> = {
  error: { box: "border-rose-200 bg-rose-50 text-rose-900 [&_svg]:text-rose-600", icon: CircleExclamationPoint },
  success: { box: "border-emerald-200 bg-emerald-50 text-emerald-900 [&_svg]:text-emerald-600", icon: CircleCheck },
  info: { box: "border-brand-200 bg-brand-50 text-brand-800 [&_svg]:text-brand-600", icon: Info },
  warning: { box: "border-amber-200 bg-amber-50 text-amber-950 [&_svg]:text-amber-600", icon: TriangleExclamationPoint },
};

export function Alert({ tone = "error", children }: { tone?: Tone; children: ReactNode }) {
  const { box, icon: Icon } = TONES[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex gap-3 rounded-lg border px-4 py-3 text-sm leading-6 ${box}`}>
      <Icon className="mt-0.5 size-[1.125rem] shrink-0" aria-hidden="true" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}
