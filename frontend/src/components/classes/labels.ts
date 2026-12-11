import type { AttendanceStatus } from "@/types/attendance";
import type { ClassPlatform, ClassStatus } from "@/types/classes";

export const PLATFORM_LABEL: Record<ClassPlatform, string> = {
  google_meet: "Google Meet",
  zoom: "Zoom",
};

export const CLASS_STATUS_LABEL: Record<ClassStatus, string> = {
  scheduled: "Scheduled",
  live: "Live now",
  completed: "Completed",
  cancelled: "Cancelled",
};

export const ATTENDANCE_LABEL: Record<AttendanceStatus, string> = {
  present: "Present",
  late: "Late",
  absent: "Absent",
  excused: "Excused",
};

const CLASS_TONES: Record<ClassStatus, string> = {
  scheduled: "bg-blue-50 text-blue-800 ring-blue-200",
  live: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  completed: "bg-slate-100 text-slate-700 ring-slate-200",
  cancelled: "bg-red-50 text-red-800 ring-red-200",
};

const ATTENDANCE_TONES: Record<AttendanceStatus, string> = {
  present: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  late: "bg-amber-50 text-amber-800 ring-amber-200",
  absent: "bg-red-50 text-red-800 ring-red-200",
  excused: "bg-slate-100 text-slate-700 ring-slate-200",
};

/** Dot colours for calendars. */
export const ATTENDANCE_DOT: Record<AttendanceStatus, string> = {
  present: "bg-emerald-500",
  late: "bg-amber-500",
  absent: "bg-red-500",
  excused: "bg-slate-400",
};

const BADGE = "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset";

export function classBadgeClass(status: ClassStatus): string {
  return `${BADGE} ${CLASS_TONES[status]}`;
}

export function attendanceBadgeClass(status: AttendanceStatus): string {
  return `${BADGE} ${ATTENDANCE_TONES[status]}`;
}
