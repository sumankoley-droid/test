import type { Metadata } from "next";

import { DocumentUpload } from "@/components/teacher/document-upload";
import { TeacherProfileForm } from "@/components/teacher/profile-form";
import { Card, PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { TeacherOwnProfile } from "@/types/api";

import { VerificationBanner } from "../verification-banner";

export const metadata: Metadata = { title: "Edit profile" };

export default async function TeacherProfilePage() {
  const profile = await serverApi<TeacherOwnProfile>("/teachers/me/profile");
  return (
    <>
      <PageHeader title="Your profile" description="Students see these details once you are verified." />
      <VerificationBanner profile={profile} />
      <Card>
        <TeacherProfileForm profile={profile} />
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Certificates and ID proof</h2>
        <p className="text-sm text-slate-600">
          Only our verification team can see these files. They are never shown to students.
        </p>
        <DocumentUpload documents={profile.documents} />
      </Card>
    </>
  );
}
