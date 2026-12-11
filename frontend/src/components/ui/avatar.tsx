/** Initials on a stationery-coloured tile, the same colour every time for the same name. */
const TONES = [
  "bg-brand-100 text-brand-800",
  "bg-[#e1eee6] text-board",
  "bg-[#fbe4de] text-[#8a2e25]",
  "bg-[#f5ebcf] text-[#6e5210]",
  "bg-[#e8e2f4] text-[#4a3978]",
  "bg-[#dcedf1] text-[#1d5360]",
];

const SIZES = {
  sm: "size-8 text-xs rounded-md",
  md: "size-10 text-sm rounded-lg",
  lg: "size-12 text-base rounded-lg",
  xl: "size-20 text-2xl rounded-xl",
};

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const first = parts[0]?.[0] ?? "?";
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}

export function Avatar({ name, size = "md" }: { name: string; size?: keyof typeof SIZES }) {
  const tone = TONES[[...name].reduce((sum, ch) => sum + ch.charCodeAt(0), 0) % TONES.length];
  return (
    <span aria-hidden="true" className={`inline-flex shrink-0 items-center justify-center font-semibold ${SIZES[size]} ${tone}`}>
      {initials(name)}
    </span>
  );
}
