import Link from "next/link";

import { Alert } from "@/components/ui/alert";
import type { TeacherOwnProfile } from "@/types/api";

/** Where the teacher stands in admin verification (Section 3). */
export function VerificationBanner({ profile }: { profile: TeacherOwnProfile }) {
  if (profile.status === "approved") {
    return (
      <Alert tone="success">
        Your profile is live.{" "}
        <Link href={`/tutors/${profile.id}`} className="font-medium underline">
          See it as students do
        </Link>
        .
      </Alert>
    );
  }
  if (profile.status === "rejected") {
    return (
      <Alert tone="error">
        Your profile was not approved: {profile.admin_note}{" "}
        <Link href="/teacher/profile" className="font-medium underline">
          Edit and resubmit
        </Link>
        .
      </Alert>
    );
  }
  if (!profile.is_profile_complete) {
    return (
      <Alert tone="warning">
        Complete your profile and upload your certificates so our team can verify you.{" "}
        <Link href="/teacher/profile" className="font-medium underline">
          Complete profile
        </Link>
        .
      </Alert>
    );
  }
  return (
    <Alert tone="info">
      Your profile is waiting for verification. Students cannot see you until it is approved.
    </Alert>
  );
}
