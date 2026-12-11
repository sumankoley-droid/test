import type { Metadata } from "next";

import { ScanConfirm } from "@/components/attendance/scan-confirm";
import { Card, PageHeader } from "@/components/ui/card";

export const metadata: Metadata = { title: "Class attendance" };

type Props = { params: Promise<{ token: string }> };

/** Where the class QR code leads. The token sits in the path, not the query, so it survives
 * the login redirect for students who were logged out. */
export default async function ScanPage({ params }: Props) {
  const { token } = await params;
  return (
    <>
      <PageHeader title="Class attendance" />
      <Card>
        <ScanConfirm token={decodeURIComponent(token)} />
      </Card>
    </>
  );
}
