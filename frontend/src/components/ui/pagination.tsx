import Link from "next/link";

import { buttonClass } from "./button";

/** Previous / next links that keep the current filters. */
export function Pagination({
  page,
  pageSize,
  total,
  basePath,
  params,
}: {
  page: number;
  pageSize: number;
  total: number;
  basePath: string;
  params: Record<string, string>;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  const href = (target: number) => `${basePath}?${new URLSearchParams({ ...params, page: String(target) })}`;
  return (
    <nav className="flex items-center justify-between border-t border-slate-200 pt-4 text-sm" aria-label="Pagination">
      <span className="text-slate-600 tabular-nums">
        Page {page} of {pages}
      </span>
      <div className="flex gap-2">
        {page > 1 && (
          <Link className={buttonClass("secondary", "", "sm")} href={href(page - 1)}>
            Previous
          </Link>
        )}
        {page < pages && (
          <Link className={buttonClass("secondary", "", "sm")} href={href(page + 1)}>
            Next
          </Link>
        )}
      </div>
    </nav>
  );
}
