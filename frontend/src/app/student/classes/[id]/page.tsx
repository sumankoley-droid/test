import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LeaveRequestForm } from "@/components/attendance/leave-request-form";
import { ClassDetails } from "@/components/classes/class-details";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { ClassDetail } from "@/types/classes";

export const metadata: Metadata = { title: "Class" };

type Props = { params: Promise<{ id: string }> };

export default async function StudentClassPage({ params }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let cls: ClassDetail;
  try {
    cls = await serverApi<ClassDetail>(`/classes/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  return (
    <>
      <ClassDetails cls={cls} viewer="student" />
      {cls.status === "scheduled" && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">Can&apos;t attend?</h2>
          <LeaveRequestForm classes={[cls]} teachers={[]} defaultClassId={cls.id} />
        </Card>
      )}
    </>
  );
}
