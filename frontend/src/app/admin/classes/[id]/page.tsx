import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AttendanceSheetEditor } from "@/components/attendance/attendance-sheet";
import { ChangesLog } from "@/components/attendance/changes-log";
import { ClassDetails } from "@/components/classes/class-details";
import { MaterialsList } from "@/components/classes/materials-list";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { AttendanceSheet } from "@/types/attendance";
import type { ClassDetail } from "@/types/classes";

export const metadata: Metadata = { title: "Class" };

type Props = { params: Promise<{ id: string }> };

/** The admin can correct attendance at any time, after the teacher's window closes. */
export default async function AdminClassPage({ params }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let cls: ClassDetail;
  try {
    cls = await serverApi<ClassDetail>(`/classes/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  const started = cls.status === "live" || cls.status === "completed";
  const sheet = started ? await serverApi<AttendanceSheet>(`/attendance/classes/${cls.id}`) : null;

  return (
    <>
      <ClassDetails cls={cls} viewer="admin" />
      {sheet && <AttendanceSheetEditor sheet={sheet} isAdmin />}
      {started && (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold">Change history</h2>
          <ChangesLog classId={cls.id} />
        </Card>
      )}
      <Card className="space-y-2">
        <h2 className="text-lg font-semibold">Study material</h2>
        <MaterialsList classId={cls.id} materials={cls.materials} />
      </Card>
    </>
  );
}
