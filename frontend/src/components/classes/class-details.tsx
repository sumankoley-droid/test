import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";
import type { ClassDetail } from "@/types/classes";

import { AttendanceBadge, ClassStatusBadge } from "./badges";
import { JoinButton } from "./join-button";
import { PLATFORM_LABEL } from "./labels";
import { MaterialsList } from "./materials-list";

type Viewer = "teacher" | "student" | "admin";

/** The class header and what each viewer may see. Students never get the meeting link here;
 * they get it from Join, inside the join window. */
export function ClassDetails({ cls, viewer }: { cls: ClassDetail; viewer: Viewer }) {
  const staff = viewer !== "student";
  return (
    <>
      <Card className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight">{cls.title}</h1>
              <ClassStatusBadge status={cls.status} />
            </div>
            <p className="text-slate-600">
              {cls.subject}
              {cls.topic ? ` · ${cls.topic}` : ""} · with {cls.teacher_name}
            </p>
            <p className="text-sm text-slate-600">
              {formatDateTime(cls.starts_at)} · {formatDuration(cls.duration_minutes)} · {PLATFORM_LABEL[cls.platform]}
              {cls.series_id ? " · part of a weekly series" : ""}
            </p>
            {cls.rescheduled_at && (
              <p className="text-xs text-slate-500">Rescheduled on {formatDateTime(cls.rescheduled_at)}</p>
            )}
          </div>
          {viewer === "student" && (
            <div className="flex flex-col items-end gap-2">
              {cls.my_attendance && <AttendanceBadge status={cls.my_attendance} />}
              {(cls.status === "scheduled" || cls.status === "live") && (
                <JoinButton classId={cls.id} canJoin={cls.can_join} opensAt={cls.join_opens_at} endsAt={cls.ends_at} />
              )}
            </div>
          )}
        </div>
        {cls.cancel_reason && <Alert>This class was cancelled: {cls.cancel_reason}</Alert>}
        {cls.notes && <p className="whitespace-pre-line text-sm text-slate-700">{cls.notes}</p>}
      </Card>

      {staff && cls.meeting_url && (
        <Card className="space-y-2 text-sm">
          <h2 className="text-lg font-semibold">Meeting</h2>
          <a href={cls.meeting_url} target="_blank" rel="noopener noreferrer" className="break-all text-brand-700 underline">
            {cls.meeting_url}
          </a>
          <p className="text-slate-600">
            {cls.meeting_id ? `Meeting ID: ${cls.meeting_id}` : ""}
            {cls.meeting_id && cls.passcode ? " · " : ""}
            {cls.passcode ? `Passcode: ${cls.passcode}` : ""}
          </p>
          <p className="text-xs text-slate-500">
            {cls.link_auto_created ? "Created automatically." : "Pasted by the teacher."} Invited students get the
            link only when they press Join.
          </p>
        </Card>
      )}

      {staff && (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold">Invited students ({cls.invitees.length})</h2>
          {cls.invitees.length === 0 ? (
            <p className="text-sm text-slate-600">Nobody is invited.</p>
          ) : (
            <p className="text-sm text-slate-700">{cls.invitees.map((i) => i.name).join(", ")}</p>
          )}
        </Card>
      )}

      {(cls.recording_url || viewer === "student") && (
        <Card className="space-y-3">
          {cls.recording_url && (
            <p className="text-sm">
              <span className="font-semibold">Recording: </span>
              <a href={cls.recording_url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">
                Watch the recording
              </a>
            </p>
          )}
          {viewer === "student" && (
            <>
              <h2 className="text-lg font-semibold">Study material</h2>
              <MaterialsList classId={cls.id} materials={cls.materials} />
            </>
          )}
        </Card>
      )}
    </>
  );
}
