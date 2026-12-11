import type { Metadata } from "next";

import { BatchManager } from "@/components/batches/batch-manager";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { Batch, TeacherStudent } from "@/types/api";

export const metadata: Metadata = { title: "Batches" };

export default async function TeacherBatchesPage() {
  const [batches, students] = await Promise.all([
    serverApi<Batch[]>("/batches"),
    serverApi<TeacherStudent[]>("/teachers/me/students"),
  ]);
  return (
    <>
      <PageHeader title="Batches" description="Named groups of your students, for assigning tests and inviting to classes." />
      <BatchManager batches={batches} students={students} />
    </>
  );
}
