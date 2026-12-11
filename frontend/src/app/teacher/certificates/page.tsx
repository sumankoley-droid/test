import type { Metadata } from "next";

import { CertificateList } from "@/components/certificates/certificate-list";
import { IssueCertificateForm } from "@/components/certificates/issue-form";
import { SignatureUpload } from "@/components/certificates/signature-upload";
import { Card, PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page, TeacherStudent } from "@/types/api";
import type { Certificate } from "@/types/certificates";

export const metadata: Metadata = { title: "Certificates" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherCertificatesPage({ searchParams }: Props) {
  const page = Math.max(1, Number((await searchParams).page) || 1);
  const [certificates, students, signature] = await Promise.all([
    serverApi<Page<Certificate>>(`/certificates/issued?page=${page}&page_size=20`),
    serverApi<TeacherStudent[]>("/teachers/me/students"),
    serverApi<{ has_signature: boolean }>("/certificates/teacher-signature"),
  ]);

  return (
    <>
      <PageHeader
        title="Certificates"
        description="Course Completion, Test Achievement and Merit certificates are issued automatically. Issue others here."
      />
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Issue a certificate</h2>
        <IssueCertificateForm mode="teacher" students={students} />
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Your signature</h2>
        <SignatureUpload hasSignature={signature.has_signature} />
      </Card>
      <h2 className="text-lg font-semibold">Issued to your students</h2>
      <CertificateList certificates={certificates.items} viewer="teacher" />
      <Pagination page={page} pageSize={20} total={certificates.total} basePath="/teacher/certificates" params={{}} />
    </>
  );
}
