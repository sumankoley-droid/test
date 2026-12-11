"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Select, Textarea } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { MODE_LABEL, WEEKDAYS } from "@/lib/constants";
import { formatDate, formatDay, formatINR } from "@/lib/format";
import type { Booking, FeePlan } from "@/types/api";

type Viewer = "student" | "teacher" | "admin";

const PLAN_LABEL: Record<FeePlan, string> = {
  monthly: "Monthly fee",
  one_time: "One-time fee",
  per_class: "Fee per class",
};

const PLAN_OPTION: Record<FeePlan, string> = {
  monthly: "per month",
  one_time: "once (short course)",
  per_class: "per class attended",
};

export function BookingList({ bookings, viewer }: { bookings: Booking[]; viewer: Viewer }) {
  if (bookings.length === 0) {
    return <EmptyState title="No bookings here yet" />;
  }
  return (
    <ul className="space-y-4">
      {bookings.map((booking) => (
        <li key={booking.id}>
          <BookingCard booking={booking} viewer={viewer} />
        </li>
      ))}
    </ul>
  );
}

function BookingCard({ booking, viewer }: { booking: Booking; viewer: Viewer }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [plan, setPlan] = useState<FeePlan>("monthly");
  const plans = (Object.keys(PLAN_OPTION) as FeePlan[]).filter(
    (option) => booking.fee_options[option] !== null,
  );

  async function act(path: string, body: object = {}, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true);
    setError(null);
    try {
      await api(path, { method: "POST", json: body });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const title =
    viewer === "student"
      ? `with ${booking.teacher_name}`
      : viewer === "teacher"
        ? `from ${booking.student_name}`
        : `${booking.student_name} → ${booking.teacher_name}`;
  const days = WEEKDAYS.filter((d) => booking.preferred_days.includes(d.value)).map((d) => d.label);
  const open = booking.status === "pending" || booking.status === "accepted";

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">
            {booking.subject} <span className="font-normal text-slate-600">{title}</span>
          </h3>
          <p className="text-xs text-slate-500">Requested {formatDate(booking.created_at)}</p>
        </div>
        <StatusBadge status={booking.status} />
      </div>

      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        <Detail label="Class">{booking.class_level}</Detail>
        <Detail label="Mode">{MODE_LABEL[booking.mode]}</Detail>
        <Detail label="Starts">{formatDay(booking.start_date)}</Detail>
        <Detail label="Days">{days.join(", ")}</Detail>
        <Detail label="Time">{booking.preferred_time}</Detail>
        {booking.fee_amount && (
          <Detail label={PLAN_LABEL[booking.fee_plan ?? "monthly"]}>{formatINR(booking.fee_amount)}</Detail>
        )}
      </dl>

      {booking.message && <Quote label="Student's message">{booking.message}</Quote>}
      {booking.teacher_note && <Quote label="Teacher's note">{booking.teacher_note}</Quote>}
      {booking.cancel_reason && <Quote label="Cancellation reason">{booking.cancel_reason}</Quote>}

      {booking.contact && (
        <Alert tone="info">
          <p className="font-medium">Contact {booking.contact.name}</p>
          <p className="mt-0.5 flex flex-wrap gap-x-4">
            <a href={`tel:${booking.contact.phone}`} className="underline-offset-2 hover:underline">
              {booking.contact.phone}
            </a>
            <a href={`mailto:${booking.contact.email}`} className="underline-offset-2 hover:underline">
              {booking.contact.email}
            </a>
          </p>
        </Alert>
      )}

      {error && <Alert>{error}</Alert>}

      {viewer === "teacher" && booking.status === "pending" && (
        <div className="space-y-3">
          <Field label="Note to the student (optional)">
            <Textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} rows={2} />
          </Field>
          {plans.length > 1 && (
            <Field label="Fee plan" hint="Add one-time or per-class fees on your profile to offer them">
              <Select value={plan} onChange={(e) => setPlan(e.target.value as FeePlan)}>
                {plans.map((option) => (
                  <option key={option} value={option}>
                    {formatINR(booking.fee_options[option])} {PLAN_OPTION[option]}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <div className="flex gap-2">
            <Button
              disabled={busy}
              onClick={() => act(`/bookings/${booking.id}/accept`, { note: note || null, fee_plan: plan })}
            >
              Accept
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => act(`/bookings/${booking.id}/reject`, { note: note || null }, "Decline this request?")}
            >
              Decline
            </Button>
          </div>
        </div>
      )}
      {viewer === "teacher" && booking.status === "accepted" && (
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => act(`/bookings/${booking.id}/complete`, {}, "Mark this tuition as completed?")}
        >
          Mark completed
        </Button>
      )}
      {viewer === "student" && open && (
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => act(`/bookings/${booking.id}/cancel`, {}, "Cancel this booking?")}
        >
          Cancel booking
        </Button>
      )}
      {viewer === "student" && booking.status === "completed" && !booking.has_review && (
        <ReviewForm bookingId={booking.id} />
      )}
      {viewer === "admin" && open && (
        <Button
          variant="danger"
          disabled={busy}
          onClick={() => act(`/admin/bookings/${booking.id}/cancel`, {}, "Cancel this booking for both sides?")}
        >
          Cancel booking
        </Button>
      )}
    </Card>
  );
}

function ReviewForm({ bookingId }: { bookingId: number }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await api("/reviews", {
        method: "POST",
        json: {
          booking_id: bookingId,
          rating: Number(form.get("rating")),
          comment: form.get("comment") || null,
        },
      });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3 rounded-lg bg-slate-50 p-4">
      <p className="text-sm font-medium">Rate this tuition</p>
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-3 sm:grid-cols-[120px_1fr]">
        <Field label="Rating">
          <Select name="rating" defaultValue="5">
            {[5, 4, 3, 2, 1].map((n) => (
              <option key={n} value={n}>
                {n} ★
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Review (optional)">
          <Textarea name="comment" maxLength={1000} rows={2} />
        </Field>
      </div>
      <Button type="submit" disabled={busy}>
        Submit review
      </Button>
    </form>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Quote({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="text-sm">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="whitespace-pre-line">{children}</p>
    </div>
  );
}
