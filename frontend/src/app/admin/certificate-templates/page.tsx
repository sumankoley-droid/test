import type { Metadata } from "next";

import { TemplateManager } from "@/components/certificates/template-manager";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { CertificateTemplate } from "@/types/certificates";

export const metadata: Metadata = { title: "Certificate templates" };

export default async function CertificateTemplatesPage() {
  const templates = await serverApi<CertificateTemplate[]>("/admin/certificate-templates");
  return (
    <>
      <PageHeader
        title="Certificate templates"
        description="Layout, colours, logo, background and the authorised signature for each certificate type."
      />
      <TemplateManager templates={templates} />
    </>
  );
}
