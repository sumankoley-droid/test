import { BadgeCheck } from "lucide-react";

/** "Verified", drawn like the attestation stamp on a school document. */
export function VerifiedStamp({ size = "sm" }: { size?: "sm" | "md" }) {
  const big = size === "md";
  return (
    <span
      title="Checked by the TutorNest team"
      className={`inline-flex -rotate-3 items-center gap-1 rounded-md border-[1.5px] border-brand-600/80 font-semibold text-brand-600 outline outline-1 outline-offset-2 outline-brand-600/30 ${
        big ? "px-2.5 py-1 text-sm" : "px-1.5 py-0.5 text-[0.7rem]"
      }`}
    >
      <BadgeCheck className={big ? "size-4" : "size-3.5"} strokeWidth={2.2} aria-hidden="true" />
      Verified
    </span>
  );
}
