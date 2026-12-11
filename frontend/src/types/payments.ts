// Mirrors backend/app/modules/payments/schemas.py. Money is a decimal string, e.g. "2500.00".
import type { FeePlan } from "@/types/api";

export type { FeePlan };

export type FeeDueStatus = "due" | "overdue" | "paid";
export type PaymentStatus = "created" | "paid" | "failed" | "refunded" | "partially_refunded";
export type PaymentMethod = "upi" | "card" | "netbanking" | "wallet" | "cash" | "bank_transfer";
export type RefundStatus = "requested" | "approved" | "rejected" | "processed" | "failed";
export type PayoutStatus = "pending" | "processing" | "paid" | "failed";
export type VerificationStatus = "pending" | "verified" | "rejected";

export interface FeeDue {
  id: number;
  booking_id: number;
  student_id: number;
  student_name: string;
  teacher_id: number;
  teacher_name: string;
  subject: string;
  period: string;
  period_label: string;
  description: string;
  fee_plan: FeePlan;
  classes_count: number | null;
  amount: string;
  late_fee: string;
  total: string;
  due_date: string;
  status: FeeDueStatus;
  paid_at: string | null;
  payment_id: number | null;
}

export interface Payment {
  id: number;
  fee_due_id: number | null;
  student_id: number;
  student_name: string;
  teacher_id: number | null;
  teacher_name: string | null;
  description: string | null;
  period_label: string | null;
  amount: string;
  refunded_amount: string;
  commission_amount: string;
  gateway: string;
  method: PaymentMethod | null;
  status: PaymentStatus;
  receipt_number: string | null;
  invoice_number: string | null;
  gateway_payment_id: string | null;
  failure_reason: string | null;
  note: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface PaymentConfig {
  gateway: "none" | "fake" | "razorpay";
  key_id: string | null;
  currency: string;
}

export interface CheckoutOrder {
  payment_id: number;
  gateway: "razorpay" | "fake";
  order_id: string;
  amount_paise: number;
  currency: string;
  key_id: string | null;
  name: string;
  description: string;
  prefill: { name: string; email: string; contact: string };
}

export interface Refund {
  id: number;
  payment_id: number;
  receipt_number: string | null;
  student_name: string;
  teacher_name: string | null;
  gateway: string;
  amount: string;
  reason: string;
  status: RefundStatus;
  gateway_refund_id: string | null;
  note: string | null;
  processed_at: string | null;
  created_at: string;
}

export interface Earnings {
  commission_rate: string;
  gross_collected: string;
  online_collected: string;
  offline_collected: string;
  commission: string;
  net_earnings: string;
  paid_out: string;
  payout_in_progress: string;
  /** Negative when commission on cash payments is owed to the platform. */
  pending_payout: string;
}

export interface BankDetails {
  account_holder: string;
  account_number_masked: string | null;
  ifsc: string | null;
  upi_id_masked: string | null;
  verification_status: VerificationStatus;
  rejection_reason: string | null;
  updated_at: string;
}

export interface BankDetailsAdmin {
  id: number;
  teacher_id: number;
  teacher_name: string;
  account_holder: string;
  account_number: string | null;
  ifsc: string | null;
  upi_id: string | null;
  verification_status: VerificationStatus;
  rejection_reason: string | null;
  updated_at: string;
}

export interface Payout {
  id: number;
  teacher_id: number;
  teacher_name: string;
  period_start: string;
  period_end: string;
  gross_amount: string;
  commission_amount: string;
  offline_amount: string;
  net_amount: string;
  status: PayoutStatus;
  payout_reference: string | null;
  note: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface PendingPayout {
  teacher_id: number;
  teacher_name: string;
  gross_amount: string;
  commission_amount: string;
  offline_amount: string;
  net_amount: string;
  items: number;
  bank_verified: boolean;
}

export interface FinanceSummary {
  month: string | null;
  total_revenue: string;
  online_revenue: string;
  offline_revenue: string;
  refunded: string;
  commission_earned: string;
  pending_dues: string;
  overdue_amount: string;
  overdue_count: number;
  paid_out: string;
  payments_count: number;
  bank_details_to_verify: number;
  refunds_to_review: number;
}
