import Link from "next/link";

import { buttonClass } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";
import type { ClassSummary } from "@/types/classes";

import { AttendanceBadge, ClassStatusBadge } from "./badges";
import { JoinButton } from "./join-button";
import { PLATFORM_LABEL } from "./labels";

type Viewer = "teacher" | "student" | "admin";

export function ClassList({
  classes,
  viewer,
  linkBase,
  emptyTitle = "No classes here",
}: {
  classes: ClassSummary[];
  viewer: Viewer;
  linkBase: string;
  emptyTitle?: string;
}) {
  if (classes.length === 0) return <EmptyState title={emptyTitle} />;
  return (
    <ul className="space-y-3">
      {classes.map((c) => (
        <li key={c.id}>
          <Card className="flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Link href={`${linkBase}/${c.id}`} className="font-semibold hover:underline">
                  {c.title}
                </Link>
                <ClassStatusBadge status={c.status} />
                {c.series_id && <span className="text-xs text-slate-500">Part of a series</span>}
              </div>
              <p className="text-sm text-slate-600">
                {c.subject}
                {c.topic ? ` · ${c.topic}` : ""} · {formatDateTime(c.starts_at)} ·{" "}
                {formatDuration(c.duration_minutes)} · {PLATFORM_LABEL[c.platform]}
              </p>
              <p className="text-xs text-slate-500">
                {viewer === "student"
                  ? `With ${c.teacher_name}`
                  : viewer === "admin"
                    ? `${c.teacher_name} · ${c.invitee_count} students`
                    : `${c.invitee_count} students invited`}
                {c.materials_count > 0 ? ` · ${c.materials_count} study materials` : ""}
                {c.has_recording ? " · Recording available" : ""}
              </p>
              {c.cancel_reason && <p className="text-xs text-red-700">Cancelled: {c.cancel_reason}</p>}
            </div>
            <div className="flex items-center gap-3">
              {viewer === "student" && c.my_attendance && <AttendanceBadge status={c.my_attendance} />}
              {viewer === "student" && (c.status === "scheduled" || c.status === "live") && (
                <JoinButton classId={c.id} canJoin={c.can_join} opensAt={c.join_opens_at} endsAt={c.ends_at} />
              )}
              <Link href={`${linkBase}/${c.id}`} className={buttonClass("secondary")}>
                Details
              </Link>
            </div>
          </Card>
        </li>
      ))}
    </ul>
  );
}
