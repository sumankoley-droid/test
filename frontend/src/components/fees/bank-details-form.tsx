"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import type { BankDetails } from "@/types/payments";

import { FeeBadge } from "./fee-badge";

export function BankDetailsForm({ details }: { details: BankDetails | null }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await api<BankDetails>("/fees/bank-details", {
        method: "PUT",
        json: {
          account_holder: form.get("account_holder"),
          account_number: form.get("account_number") || null,
          ifsc: form.get("ifsc") || null,
          upi_id: form.get("upi_id") || null,
        },
      });
      setSaved(true);
      formElement.reset(); // do not leave the account number on the page
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      {details && (
        <Card className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">Saved details</h2>
            <FeeBadge status={details.verification_status} />
          </div>
          <dl className="grid gap-2 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs text-slate-500">Account holder</dt>
              <dd>{details.account_holder}</dd>
            </div>
            {details.account_number_masked && (
              <div>
                <dt className="text-xs text-slate-500">Account</dt>
                <dd>
                  {details.account_number_masked} · {details.ifsc}
                </dd>
              </div>
            )}
            {details.upi_id_masked && (
              <div>
                <dt className="text-xs text-slate-500">UPI ID</dt>
                <dd>{details.upi_id_masked}</dd>
              </div>
            )}
            <div>
              <dt className="text-xs text-slate-500">Last changed</dt>
              <dd>{formatDate(details.updated_at)}</dd>
            </div>
          </dl>
          {details.verification_status === "pending" && (
            <Alert tone="info">Waiting for the admin to verify these details. Payouts start once they are verified.</Alert>
          )}
          {details.verification_status === "rejected" && (
            <Alert tone="error">Not verified: {details.rejection_reason}. Please enter them again.</Alert>
          )}
        </Card>
      )}

      <Card>
        <form onSubmit={onSubmit} className="space-y-4">
          <h2 className="font-semibold">{details ? "Change bank details" : "Add bank details"}</h2>
          {error && <Alert>{error}</Alert>}
          {saved && <Alert tone="success">Saved. The admin will verify them before your next payout.</Alert>}
          <Field label="Account holder name">
            <Input name="account_holder" required minLength={2} maxLength={120} defaultValue={details?.account_holder ?? ""} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Account number" hint="9 to 18 digits">
              <Input name="account_number" inputMode="numeric" autoComplete="off" pattern="[0-9 ]{9,22}" />
            </Field>
            <Field label="IFSC" hint="e.g. SBIN0001234">
              <Input name="ifsc" autoComplete="off" maxLength={11} className="uppercase" />
            </Field>
          </div>
          <Field label="UPI ID (optional)" hint="e.g. name@okaxis. Give a bank account, a UPI ID, or both.">
            <Input name="upi_id" autoComplete="off" maxLength={300} />
          </Field>
          <p className="text-xs text-slate-500">
            Your account number and UPI ID are stored encrypted, and only the admin can see them in full.
          </p>
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save bank details"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
