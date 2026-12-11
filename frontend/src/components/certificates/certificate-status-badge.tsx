import type { CertificateStatus } from "@/types/certificates";

const TONES: Record<CertificateStatus, string> = {
  valid: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  revoked: "bg-red-50 text-red-800 ring-red-200",
};

export function CertificateStatusBadge({ status }: { status: CertificateStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${TONES[status]}`}
    >
      {status}
    </span>
  );
}
