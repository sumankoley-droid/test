// Mirrors the FastAPI response schemas (backend/app/modules/*/schemas.py).
// Money and ratings arrive as decimal strings, e.g. "2500.00"; datetimes as ISO strings in UTC.

export type UserRole = "admin" | "teacher" | "student";

export interface User {
  id: number;
  name: string;
  email: string;
  phone: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type TeacherStatus = "pending" | "approved" | "rejected" | "suspended";
export type TeachingMode = "online" | "offline" | "both";
export type DocumentKind = "certificate" | "id_proof" | "other";

export interface TeacherPublic {
  id: number;
  name: string;
  subjects: string[];
  classes: string[];
  qualification: string | null;
  experience_years: number | null;
  monthly_fee: string | null;
  one_time_fee: string | null;
  per_class_fee: string | null;
  mode: TeachingMode | null;
  city: string | null;
  area: string | null;
  bio: string | null;
  rating_avg: string;
  rating_count: number;
}

export interface TeacherDocument {
  id: number;
  kind: DocumentKind;
  original_name: string;
  created_at: string;
}

export interface TeacherOwnProfile extends TeacherPublic {
  status: TeacherStatus;
  admin_note: string | null;
  reviewed_at: string | null;
  is_profile_complete: boolean;
  documents: TeacherDocument[];
}

export interface TeacherAdminView extends TeacherOwnProfile {
  user: User;
  created_at: string;
}

export type BookingStatus = "pending" | "accepted" | "rejected" | "cancelled" | "completed";

/** How a booking is billed; the teacher picks it when accepting (Section 16.2). */
export type FeePlan = "monthly" | "one_time" | "per_class";

/** The teacher's fee for each plan (null = not offered). */
export interface FeeOptions {
  monthly: string | null;
  one_time: string | null;
  per_class: string | null;
}
export type LessonMode = "online" | "offline";
export type Weekday = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";

export interface ContactInfo {
  name: string;
  email: string;
  phone: string;
}

export interface Booking {
  id: number;
  status: BookingStatus;
  subject: string;
  class_level: string;
  mode: LessonMode;
  preferred_days: Weekday[];
  preferred_time: string;
  start_date: string;
  message: string | null;
  teacher_note: string | null;
  fee_plan: FeePlan | null;
  fee_amount: string | null;
  fee_options: FeeOptions;
  teacher_id: number;
  teacher_name: string;
  student_id: number;
  student_name: string;
  contact: ContactInfo | null;
  has_review: boolean;
  created_at: string;
  responded_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
}

export interface Review {
  id: number;
  rating: number;
  comment: string | null;
  student_name: string;
  created_at: string;
}

export interface AppNotification {
  id: number;
  title: string;
  message: string;
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface DashboardStats {
  pending_teachers: number;
  approved_teachers: number;
  students: number;
  active_bookings: number;
  total_bookings: number;
}

// Feature modules keep their own type files next to this one (exams.ts, classes.ts, ...).

export interface TeacherStudent {
  id: number;
  name: string;
  email: string;
  phone: string;
  booking_id: number;
  booking_status: BookingStatus;
  subject: string;
}

export interface StudentSummary {
  id: number;
  name: string;
  email: string;
}

export interface Batch {
  id: number;
  name: string;
  students: StudentSummary[];
}

/** Who a test or class is for: everyone, chosen students, and/or batches. */
export interface Audience {
  all_students: boolean;
  student_ids: number[];
  batch_ids: number[];
}

export interface SettingInfo {
  key: string;
  value: number | boolean | string;
  default: number | boolean | string;
  kind: "int" | "number" | "bool" | "text";
  label: string;
  group: string;
  minimum: number | null;
  maximum: number | null;
}
