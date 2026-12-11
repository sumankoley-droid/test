// Mirrors backend/app/modules/attendance/schemas.py.
import type { ClassStatus } from "./classes";

export type AttendanceStatus = "present" | "late" | "absent" | "excused";
export type AttendanceSource = "join" | "qr" | "teacher" | "admin" | "import" | "leave" | "system";
export type LeaveStatus = "pending" | "approved" | "rejected" | "cancelled";

export interface AttendanceSummary {
  held: number;
  present: number;
  late: number;
  absent: number;
  excused: number;
  /** (present + late) / (held - excused); null when nothing counts yet. */
  percent: number | null;
}

export interface SheetEntry {
  student_id: number;
  name: string;
  email: string;
  status: AttendanceStatus | null;
  source: AttendanceSource | null;
  join_time: string | null;
  edited_at: string | null;
}

export interface AttendanceSheet {
  class_id: number;
  title: string;
  subject: string;
  starts_at: string;
  ends_at: string;
  status: ClassStatus;
  can_edit: boolean;
  edit_deadline: string | null;
  has_provider_report: boolean;
  entries: SheetEntry[];
  summary: AttendanceSummary;
}

export interface AttendanceChange {
  id: number;
  student_id: number;
  student_name: string;
  old_status: AttendanceStatus | null;
  new_status: AttendanceStatus;
  source: AttendanceSource;
  changed_by_name: string | null;
  changed_at: string;
  note: string | null;
}

export interface QrCode {
  data_uri: string;
  url: string;
  expires_at: string;
}

export interface ScanResult {
  class_id: number;
  class_title: string;
  status: AttendanceStatus;
}

export interface ImportResult {
  matched: number;
  updated: number;
  unmatched: string[];
}

export interface CalendarEntry {
  date: string;
  class_id: number;
  title: string;
  subject: string;
  teacher_name: string;
  starts_at: string;
  status: AttendanceStatus;
}

export interface StudentReport {
  minimum_percent: number;
  overall: AttendanceSummary;
  by_teacher: { teacher_id: number; teacher_name: string; summary: AttendanceSummary }[];
  monthly: { month: string; summary: AttendanceSummary }[];
  month: string;
  days: CalendarEntry[];
}

export interface StudentAttendanceRow {
  student_id: number;
  name: string;
  email: string;
  summary: AttendanceSummary;
  below_minimum: boolean;
}

export interface ClassAttendanceRow {
  class_id: number;
  title: string;
  subject: string;
  starts_at: string;
  teacher_name: string;
  summary: AttendanceSummary;
}

export interface AdminAttendanceOverview {
  minimum_percent: number;
  totals: AttendanceSummary;
  teachers: { teacher_id: number; name: string; classes_held: number; summary: AttendanceSummary }[];
  students: StudentAttendanceRow[];
}

export interface LeaveRequest {
  id: number;
  student_id: number;
  student_name: string;
  teacher_id: number;
  teacher_name: string;
  class_id: number | null;
  class_title: string | null;
  class_starts_at: string | null;
  leave_date: string | null;
  reason: string;
  status: LeaveStatus;
  teacher_note: string | null;
  created_at: string;
  decided_at: string | null;
}
