import Link from "next/link";

/** The TutorNest mark: an egg resting in a woven nest, on an ink-blue tile. */
export function LogoMark({ size = 32 }: { size?: number }) {
  const ink = "var(--color-brand-600)";
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill={ink} />
      <ellipse cx="16" cy="13.4" rx="4.6" ry="5.6" fill="#fff" />
      {/* The nest's bowl sits in front of the egg; its ink outline separates the two. */}
      <path d="M5 16.6h22c0 5.5-4.9 9.4-11 9.4S5 22.1 5 16.6z" fill="#fff" stroke={ink} strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M8.4 19.6c2.4 1 4.9 1.5 7.6 1.5s5.2-.5 7.6-1.5" fill="none" stroke={ink} strokeWidth="1.3" strokeLinecap="round" />
      <path d="M10.6 22.8c1.7.6 3.5.9 5.4.9s3.7-.3 5.4-.9" fill="none" stroke={ink} strokeWidth="1.3" strokeLinecap="round" />
    </svg>
  );
}

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="flex items-center gap-2.5 rounded-md" aria-label="TutorNest home">
      <LogoMark />
      <span className="text-[1.15rem] font-semibold tracking-tight text-slate-900">TutorNest</span>
    </Link>
  );
}
