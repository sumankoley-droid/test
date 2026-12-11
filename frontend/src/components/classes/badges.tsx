import type { AttendanceStatus } from "@/types/attendance";
import type { ClassStatus } from "@/types/classes";

import { ATTENDANCE_LABEL, CLASS_STATUS_LABEL, attendanceBadgeClass, classBadgeClass } from "./labels";

export function ClassStatusBadge({ status }: { status: ClassStatus }) {
  return <span className={classBadgeClass(status)}>{CLASS_STATUS_LABEL[status]}</span>;
}

export function AttendanceBadge({ status }: { status: AttendanceStatus | null }) {
  if (!status) return <span className="text-xs text-slate-500">Not marked</span>;
  return <span className={attendanceBadgeClass(status)}>{ATTENDANCE_LABEL[status]}</span>;
}
