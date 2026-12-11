import type { Metadata } from "next";

import { NotificationList } from "@/components/notifications/notification-list";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { AppNotification, Page } from "@/types/api";

export const metadata: Metadata = { title: "Notifications" };

export default async function StudentNotificationsPage() {
  const notifications = await serverApi<Page<AppNotification>>("/notifications?page_size=50");
  return (
    <>
      <PageHeader title="Notifications" />
      <NotificationList notifications={notifications.items} />
    </>
  );
}
