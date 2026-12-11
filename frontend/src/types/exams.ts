// Online exams (Section 6). Mirrors backend/app/modules/exams/schemas.py.
// Marks and scores arrive as decimal strings ("2.00"); datetimes as ISO strings in UTC.

export type ExamStatus = "draft" | "scheduled" | "live" | "closed" | "results_published";
export type QuestionType =
  | "mcq_single"
  | "mcq_multiple"
  | "true_false"
  | "fill_blank"
  | "short_answer"
  | "long_answer"
  | "file_upload";
export type ResultRelease = "instant" | "on_publish";
export type AttemptStatus = "in_progress" | "submitted" | "auto_submitted" | "evaluated";
export type SubmitReason = "manual" | "time_up" | "tab_switches" | "removed";
export type ReviewOutcome = "correct" | "wrong" | "unanswered" | "pending";

export const QUESTION_TYPE_LABEL: Record<QuestionType, string> = {
  mcq_single: "MCQ, one correct",
  mcq_multiple: "MCQ, several correct",
  true_false: "True / False",
  fill_blank: "Fill in the blank",
  short_answer: "Short answer",
  long_answer: "Long answer",
  file_upload: "File upload",
};

export const EXAM_STATUS_LABEL: Record<ExamStatus, string> = {
  draft: "Draft",
  scheduled: "Scheduled",
  live: "Live",
  closed: "Closed",
  results_published: "Results published",
};

export const OPTION_TYPES: QuestionType[] = ["mcq_single", "mcq_multiple", "true_false"];
export const MANUAL_TYPES: QuestionType[] = ["short_answer", "long_answer", "file_upload"];

export interface QuestionOption {
  id: number;
  text: string;
  is_correct: boolean;
  position: number;
}

export interface Question {
  id: number;
  subject: string;
  chapter: string | null;
  type: QuestionType;
  text: string;
  has_image: boolean;
  marks: string;
  explanation: string | null;
  options: QuestionOption[];
  accepted_answers: string[];
  created_at: string;
  used_in_tests: number;
  locked: boolean;
}

export interface QuestionWrite {
  subject: string;
  chapter: string | null;
  type: QuestionType;
  text: string;
  marks: string;
  explanation: string | null;
  options: { text: string; is_correct: boolean }[];
  accepted_answers: string[];
}

export interface QuestionFacets {
  subjects: string[];
  chapters: string[];
}

export interface BulkRow {
  row: number;
  question: QuestionWrite | null;
  errors: string[];
  values: Record<string, string>;
}

export interface BulkPreview {
  rows: BulkRow[];
  valid: number;
  invalid: number;
}

export interface ExamSettings {
  title: string;
  subject: string;
  chapter: string | null;
  instructions: string | null;
  duration_minutes: number;
  starts_at: string;
  ends_at: string;
  total_marks: string;
  pass_marks: string;
  negative_marking: boolean;
  negative_marks_per_wrong: string;
  shuffle_questions: boolean;
  shuffle_options: boolean;
  result_release: ResultRelease;
  show_correct_answers: boolean;
  max_attempts: number;
  max_tab_switches: number | null;
}

export interface ExamSummary extends ExamSettings {
  id: number;
  status: ExamStatus;
  question_count: number;
  assigned_count: number;
  attempt_count: number;
  pending_evaluation: number;
  has_question_paper: boolean;
  question_paper_name: string | null;
  removed: boolean;
  removed_reason: string | null;
  published_at: string | null;
  results_published_at: string | null;
  created_at: string;
}

export interface ExamDetail extends ExamSummary {
  questions: Question[];
  editable: boolean;
  can_publish_results: boolean;
}

export interface AdminExamRow extends ExamSummary {
  teacher_id: number;
  teacher_name: string;
  average_percentage: number | null;
}

export interface AssignedStudent {
  id: number;
  name: string;
  email: string;
}

export interface StudentExamCard {
  id: number;
  title: string;
  subject: string;
  chapter: string | null;
  teacher_name: string;
  status: ExamStatus;
  starts_at: string;
  ends_at: string;
  duration_minutes: number;
  total_marks: string;
  pass_marks: string;
  question_count: number;
  attempts_used: number;
  max_attempts: number;
  in_progress_attempt_id: number | null;
  latest_attempt_id: number | null;
  result_visible: boolean;
  best_score: string | null;
  best_percentage: number | null;
  passed: boolean | null;
}

export interface ExamOverview extends StudentExamCard {
  instructions: string | null;
  negative_marking: boolean;
  negative_marks_per_wrong: string;
  result_release: ResultRelease;
  show_correct_answers: boolean;
  max_tab_switches: number | null;
  has_question_paper: boolean;
  can_start: boolean;
  blocked_reason: string | null;
}

export interface AttemptQuestion {
  id: number;
  number: number;
  type: QuestionType;
  text: string;
  has_image: boolean;
  marks: string;
  options: { id: number; text: string }[];
}

export interface AnswerState {
  question_id: number;
  selected_option_ids: number[];
  text_answer: string | null;
  file_name: string | null;
  marked_for_review: boolean;
}

export interface AttemptState {
  attempt_id: number;
  exam_id: number;
  exam_title: string;
  subject: string;
  status: AttemptStatus;
  attempt_number: number;
  started_at: string;
  deadline_at: string;
  server_now: string;
  remaining_seconds: number;
  tab_switch_count: number;
  max_tab_switches: number | null;
  questions: AttemptQuestion[];
  answers: AnswerState[];
}

export interface TabSwitchResult {
  tab_switch_count: number;
  max_tab_switches: number | null;
  submitted: boolean;
}

export interface ReviewOption {
  id: number;
  text: string;
  selected: boolean;
  is_correct: boolean | null;
}

export interface ReviewItem {
  number: number;
  question_id: number;
  answer_id: number | null;
  type: QuestionType;
  text: string;
  has_image: boolean;
  marks: string;
  options: ReviewOption[];
  text_answer: string | null;
  file_name: string | null;
  outcome: ReviewOutcome;
  marks_awarded: string | null;
  accepted_answers: string[] | null;
  explanation: string | null;
  teacher_comment: string | null;
}

export interface AttemptBrief {
  attempt_id: number;
  attempt_number: number;
  status: AttemptStatus;
  submitted_at: string | null;
  score: string | null;
  result_visible: boolean;
}

export interface AttemptResult {
  attempt_id: number;
  exam_id: number;
  exam_title: string;
  subject: string;
  teacher_name: string;
  student_id: number;
  student_name: string;
  attempt_number: number;
  status: AttemptStatus;
  submit_reason: SubmitReason | null;
  result_visible: boolean;
  message: string | null;
  score: string | null;
  total_marks: string;
  pass_marks: string;
  percentage: number | null;
  passed: boolean | null;
  correct_count: number | null;
  wrong_count: number | null;
  unanswered_count: number | null;
  time_taken_seconds: number | null;
  rank: number | null;
  ranked_students: number | null;
  started_at: string;
  submitted_at: string | null;
  tab_switch_count: number;
  show_correct_answers: boolean;
  review: ReviewItem[];
  attempts: AttemptBrief[];
}

export interface EvaluationItem {
  answer_id: number;
  attempt_id: number;
  exam_id: number;
  exam_title: string;
  student_id: number;
  student_name: string;
  question_id: number;
  question_text: string;
  question_type: QuestionType;
  max_marks: string;
  text_answer: string | null;
  file_name: string | null;
  marks_awarded: string | null;
  teacher_comment: string | null;
  submitted_at: string | null;
}

export interface GradeResult {
  answer_id: number;
  marks_awarded: string;
  attempt_id: number;
  attempt_status: AttemptStatus;
  attempt_score: string | null;
}

export interface AnalysisSummary {
  assigned: number;
  attempted: number;
  evaluated: number;
  awaiting_evaluation: number;
  average_score: string | null;
  highest_score: string | null;
  lowest_score: string | null;
  average_percentage: number | null;
  pass_percentage: number | null;
}

export type StudentProgressStatus = "not_attempted" | "in_progress" | "awaiting_evaluation" | "evaluated";

export interface StudentResultRow {
  student_id: number;
  name: string;
  email: string;
  attempts_used: number;
  status: StudentProgressStatus;
  attempt_id: number | null;
  score: string | null;
  percentage: number | null;
  passed: boolean | null;
  rank: number | null;
  time_taken_seconds: number | null;
  submitted_at: string | null;
  tab_switch_count: number | null;
}

export interface QuestionStat {
  question_id: number;
  number: number;
  text: string;
  type: QuestionType;
  marks: string;
  correct: number;
  wrong: number;
  unanswered: number;
  pending: number;
  percent_wrong: number | null;
}

export interface ExamAnalysis {
  exam: ExamSummary;
  summary: AnalysisSummary;
  students: StudentResultRow[];
  questions: QuestionStat[];
}

export interface ProgressPoint {
  exam_id: number;
  title: string;
  subject: string;
  date: string;
  score: string;
  total_marks: string;
  percentage: number;
  passed: boolean;
}

export interface SubjectPerformance {
  subject: string;
  tests: number;
  average_percentage: number;
  best_percentage: number;
}

export interface Progress {
  points: ProgressPoint[];
  subjects: SubjectPerformance[];
}

/** "2.00" -> "2", "1.75" -> "1.75". */
export function formatMarks(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  return Number.isInteger(number) ? String(number) : String(Number(number.toFixed(2)));
}
