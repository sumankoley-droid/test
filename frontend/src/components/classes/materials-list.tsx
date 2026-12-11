import { formatDate } from "@/lib/format";
import type { ClassMaterial } from "@/types/classes";

/** Study material links. Files open through the API, which checks the viewer is invited. */
export function MaterialsList({ classId, materials }: { classId: number; materials: ClassMaterial[] }) {
  if (materials.length === 0) return <p className="text-sm text-slate-600">No study material yet.</p>;
  return (
    <ul className="divide-y divide-slate-100 text-sm">
      {materials.map((m) => (
        <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <a
            href={m.has_file ? `/api/v1/classes/${classId}/materials/${m.id}/file` : (m.url ?? "#")}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-brand-700 hover:underline"
          >
            {m.title}
          </a>
          <span className="text-xs text-slate-500">
            {m.has_file ? (m.original_name ?? "File") : "Link"} · {formatDate(m.created_at)}
          </span>
        </li>
      ))}
    </ul>
  );
}
