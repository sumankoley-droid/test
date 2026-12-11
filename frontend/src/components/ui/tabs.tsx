import Link from "next/link";

/** Tabs that are links: each sets ?<param>=<value> on `basePath`, keeping `keep` params. */
export function LinkTabs({
  basePath,
  current,
  options,
  param = "status",
  keep = {},
}: {
  basePath: string;
  current: string;
  options: { value: string; label: string }[];
  param?: string;
  keep?: Record<string, string>;
}) {
  return (
    <nav className="flex flex-wrap gap-1 border-b border-slate-200">
      {options.map((option) => {
        const active = option.value === current;
        const query = new URLSearchParams({ ...keep, [param]: option.value });
        return (
          <Link
            key={option.value}
            href={`${basePath}?${query}`}
            aria-current={active ? "page" : undefined}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${
              active
                ? "border-brand-600 font-medium text-brand-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            {option.label}
          </Link>
        );
      })}
    </nav>
  );
}
