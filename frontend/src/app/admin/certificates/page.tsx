import type { Metadata } from "next";

import { CertificateList } from "@/components/certificates/certificate-list";
import { IssueCertificateForm } from "@/components/certificates/issue-form";
import { buttonClass } from "@/components/ui/button";
import { Card, PageHeader } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/field";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import { CERTIFICATE_TYPE_LABEL, type Certificate, type CertificateType } from "@/types/certificates";

export const metadata: Metadata = { title: "Certificates" };

const STATUSES = [
  { value: "all", label: "All" },
  { value: "valid", label: "Valid" },
  { value: "revoked", label: "Revoked" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminCertificatesPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "all";
  const type = typeof raw.type === "string" && raw.type in CERTIFICATE_TYPE_LABEL ? raw.type : "";
  const q = typeof raw.q === "string" ? raw.q.trim() : "";
  const page = Math.max(1, Number(raw.page) || 1);

  const filters: Record<string, string> = {};
  if (status !== "all") filters.status = status;
  if (type) filters.type = type;
  if (q) filters.q = q;
  const query = new URLSearchParams({ ...filters, page: String(page), page_size: "20" });
  const certificates = await serverApi<Page<Certificate>>(`/admin/certificates?${query}`);
  const keep: Record<string, string> = { ...(type ? { type } : {}), ...(q ? { q } : {}) };

  return (
    <>
      <PageHeader title="Certificates" description="Every certificate issued on the platform. Only admins can revoke." />
      <LinkTabs basePath="/admin/certificates" current={status} options={STATUSES} keep={keep} />
      <form action="/admin/certificates" className="flex flex-wrap gap-2">
        <input type="hidden" name="status" value={status} />
        <Input name="q" defaultValue={q} placeholder="Number, student or title" aria-label="Search certificates" className="max-w-xs" />
        <Select name="type" defaultValue={type} aria-label="Certificate type" className="max-w-xs">
          <option value="">All types</option>
          {(Object.keys(CERTIFICATE_TYPE_LABEL) as CertificateType[]).map((value) => (
            <option key={value} value={value}>
              {CERTIFICATE_TYPE_LABEL[value]}
            </option>
          ))}
        </Select>
        <button type="submit" className={buttonClass("secondary")}>
          Filter
        </button>
      </form>
      <CertificateList certificates={certificates.items} viewer="admin" />
      <Pagination
        page={page}
        pageSize={20}
        total={certificates.total}
        basePath="/admin/certificates"
        params={{ ...keep, status }}
      />
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Issue a certificate</h2>
        <IssueCertificateForm mode="admin" />
      </Card>
    </>
  );
}
