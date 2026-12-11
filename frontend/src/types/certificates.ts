// Mirrors backend/app/modules/certificates/schemas.py.

export type CertificateType = "course_completion" | "test_achievement" | "merit" | "participation";
export type CertificateStatus = "valid" | "revoked";

export const CERTIFICATE_TYPE_LABEL: Record<CertificateType, string> = {
  course_completion: "Course Completion",
  test_achievement: "Test Achievement",
  merit: "Merit",
  participation: "Participation",
};

export interface Certificate {
  id: number;
  number: string;
  type: CertificateType;
  title: string;
  student_id: number;
  student_name: string;
  teacher_name: string | null;
  booking_id: number | null;
  exam_id: number | null;
  score_text: string | null;
  grade: string | null;
  rank: number | null;
  period_start: string | null;
  period_end: string | null;
  issued_at: string;
  status: CertificateStatus;
  revoked_at: string | null;
  revoke_reason: string | null;
  verify_url: string;
}

export interface CertificateIssue {
  student_id: number;
  type: CertificateType;
  title?: string | null;
  booking_id?: number | null;
  exam_id?: number | null;
  score_text?: string | null;
  grade?: string | null;
  rank?: number | null;
  period_start?: string | null;
  period_end?: string | null;
}

export interface VerificationResult {
  number: string;
  status: CertificateStatus;
  valid: boolean;
  type: CertificateType;
  student_name: string;
  title: string;
  issued_on: string;
  revoked_on: string | null;
}

export type TemplateFont = "Helvetica" | "Times-Roman" | "Courier";

export interface TemplateLayout {
  title: string | null;
  primary_color: string;
  accent_color: string;
  text_color: string;
  font: TemplateFont;
  show_border: boolean;
  footer_text: string | null;
}

export interface CertificateTemplate {
  id: number;
  type: CertificateType;
  name: string;
  layout: TemplateLayout;
  is_active: boolean;
  has_background: boolean;
  has_logo: boolean;
  has_signature: boolean;
  created_at: string;
}

export type TemplateImageKind = "background" | "logo" | "signature";
