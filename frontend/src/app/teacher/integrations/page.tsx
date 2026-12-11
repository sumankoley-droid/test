import type { Metadata } from "next";

import { IntegrationsPanel } from "@/components/integrations/integrations-panel";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { IntegrationStatus } from "@/types/integrations";

export const metadata: Metadata = { title: "Meet and Zoom" };

const GOOGLE_ERRORS: Record<string, string> = {
  denied: "Google access was not granted, so nothing changed.",
  expired: "The Google sign-in took too long or was not started here. Try connecting again.",
  session: "Log in to TutorNest in this browser as the teacher who started the connection, then try again.",
  not_configured: "Google Meet is not set up on this server.",
  no_offline:
    "Google did not allow offline access. Remove TutorNest under Third-party access in your Google account, then connect again.",
  failed: "Google could not complete the sign-in. Try again in a moment.",
};

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherIntegrationsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = await serverApi<IntegrationStatus>("/integrations/status");
  const reason = typeof raw.reason === "string" ? raw.reason : "failed";

  return (
    <>
      <PageHeader
        title="Meet and Zoom"
        description="Create class links automatically and import attendance from the meeting's participant report."
      />
      {raw.google === "connected" && <Alert tone="success">Your Google account is connected.</Alert>}
      {raw.google === "error" && <Alert>{GOOGLE_ERRORS[reason] ?? GOOGLE_ERRORS.failed}</Alert>}
      <IntegrationsPanel status={status} />
    </>
  );
}
