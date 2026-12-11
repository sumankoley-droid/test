import type { Metadata } from "next";

import { SettingsForm } from "@/components/admin/settings-form";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { SettingInfo } from "@/types/api";

export const metadata: Metadata = { title: "Settings" };

export default async function AdminSettingsPage() {
  const settings = await serverApi<SettingInfo[]>("/admin/settings");
  return (
    <>
      <PageHeader title="Platform settings" description="Commission, fee rules, attendance rules, certificates and GST." />
      <SettingsForm settings={settings} />
    </>
  );
}
