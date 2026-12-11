import type { Metadata } from "next";

import { ExamSettingsForm } from "@/components/exams/exam-settings-form";
import { Card, PageHeader } from "@/components/ui/card";

export const metadata: Metadata = { title: "New test" };

export default function NewTestPage() {
  return (
    <>
      <PageHeader title="New test" description="Settings first. You add questions and assign students on the next page." />
      <Card>
        <ExamSettingsForm />
      </Card>
    </>
  );
}
