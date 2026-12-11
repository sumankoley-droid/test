import type { Metadata } from "next";

import { ClassForm } from "@/components/classes/class-form";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { Batch, TeacherOwnProfile, TeacherStudent } from "@/types/api";

export const metadata: Metadata = { title: "Schedule a class" };

export default async function NewClassPage() {
  const [profile, students, batches] = await Promise.all([
    serverApi<TeacherOwnProfile>("/teachers/me/profile"),
    serverApi<TeacherStudent[]>("/teachers/me/students"),
    serverApi<Batch[]>("/batches"),
  ]);
  return (
    <>
      <PageHeader
        title="Schedule a class"
        description="Invited students see the class in My Classes and can join from 10 minutes before it starts."
      />
      {profile.status === "approved" ? (
        <ClassForm subjects={profile.subjects} students={students} batches={batches} />
      ) : (
        <Alert tone="warning">Only verified teachers can schedule classes. Your profile is {profile.status}.</Alert>
      )}
    </>
  );
}
