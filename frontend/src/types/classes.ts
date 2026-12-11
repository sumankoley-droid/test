// Mirrors backend/app/modules/classes/schemas.py.
import type { AttendanceStatus } from "./attendance";

export type ClassPlatform = "google_meet" | "zoom";
export type ClassStatus = "scheduled" | "live" | "completed" | "cancelled";
export type ClassView = "upcoming" | "today" | "past" | "all";

export interface ClassMaterial {
  id: number;
  title: string;
  url: string | null;
  has_file: boolean;
  original_name: string | null;
  created_at: string;
}

export interface ClassSummary {
  id: number;
  title: string;
  topic: string | null;
  subject: string;
  starts_at: string;
  ends_at: string;
  duration_minutes: number;
  platform: ClassPlatform;
  status: ClassStatus;
  teacher_id: number;
  teacher_name: string;
  invitee_count: number;
  series_id: string | null;
  has_recording: boolean;
  materials_count: number;
  join_opens_at: string;
  /** Students: the Join button is active now. */
  can_join: boolean;
  my_attendance: AttendanceStatus | null;
  cancel_reason: string | null;
}

export interface ClassDetail extends ClassSummary {
  notes: string | null;
  /** Teachers and admins only; students get the link from POST /classes/{id}/join. */
  meeting_url: string | null;
  meeting_id: string | null;
  passcode: string | null;
  link_auto_created: boolean;
  recording_url: string | null;
  rescheduled_at: string | null;
  materials: ClassMaterial[];
  invitees: { id: number; name: string; email: string }[];
  can_edit: boolean;
}

export interface JoinInfo {
  meeting_url: string;
  meeting_id: string | null;
  passcode: string | null;
  attendance_status: AttendanceStatus;
}
