import type { Metadata } from "next";

import { CertificateList } from "@/components/certificates/certificate-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { Certificate } from "@/types/certificates";

export const metadata: Metadata = { title: "My certificates" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function StudentCertificatesPage({ searchParams }: Props) {
  const page = Math.max(1, Number((await searchParams).page) || 1);
  const certificates = await serverApi<Page<Certificate>>(`/certificates/mine?page=${page}&page_size=20`);
  return (
    <>
      <PageHeader
        title="My certificates"
        description="Download them as PDF, or share the verification link with a school or employer."
      />
      <CertificateList certificates={certificates.items} viewer="student" />
      <Pagination page={page} pageSize={20} total={certificates.total} basePath="/student/certificates" params={{}} />
    </>
  );
}
