import type { Metadata } from "next";

import { BulkUpload } from "@/components/exams/bulk-upload";
import { PageHeader } from "@/components/ui/card";

export const metadata: Metadata = { title: "Bulk question upload" };

export default function BulkUploadPage() {
  return (
    <>
      <PageHeader
        title="Bulk question upload"
        description="Upload many questions from Excel or CSV. Every row is checked before anything is saved."
      />
      <BulkUpload />
    </>
  );
}
