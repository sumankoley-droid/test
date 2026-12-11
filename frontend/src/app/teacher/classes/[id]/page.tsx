import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AttendanceSheetEditor } from "@/components/attendance/attendance-sheet";
import { ChangesLog } from "@/components/attendance/changes-log";
import { QrPanel } from "@/components/attendance/qr-panel";
import { ClassDetails } from "@/components/classes/class-details";
import { ClassManagePanel } from "@/components/classes/class-manage-panel";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { Batch, TeacherStudent } from "@/types/api";
import type { AttendanceSheet } from "@/types/attendance";
import type { ClassDetail } from "@/types/classes";

export const metadata: Metadata = { title: "Class" };

type Props = { params: Promise<{ id: string }> };

async function loadClass(id: string): Promise<ClassDetail | null> {
  if (!/^\d+$/.test(id)) return null;
  try {
    return await serverApi<ClassDetail>(`/classes/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export default async function TeacherClassPage({ params }: Props) {
  const cls = await loadClass((await params).id);
  if (!cls) notFound();

  const started = cls.status === "live" || cls.status === "completed";
  const [sheet, students, batches] = await Promise.all([
    started ? serverApi<AttendanceSheet>(`/attendance/classes/${cls.id}`) : null,
    cls.can_edit ? serverApi<TeacherStudent[]>("/teachers/me/students") : [],
    cls.can_edit ? serverApi<Batch[]>("/batches") : [],
  ]);

  return (
    <>
      <ClassDetails cls={cls} viewer="teacher" />
      {(cls.status === "scheduled" || cls.status === "live") && <QrPanel classId={cls.id} />}
      {sheet && <AttendanceSheetEditor sheet={sheet} />}
      {started && (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold">Change history</h2>
          <ChangesLog classId={cls.id} />
        </Card>
      )}
      <ClassManagePanel cls={cls} students={students ?? []} batches={batches ?? []} />
    </>
  );
}
