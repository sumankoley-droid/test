"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import type { AppNotification } from "@/types/api";

export function NotificationList({ notifications }: { notifications: AppNotification[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  async function post(path: string) {
    try {
      await api(path, { method: "POST" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (notifications.length === 0) return <EmptyState title="No notifications yet" />;

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      {notifications.some((n) => !n.is_read) && (
        <Button variant="secondary" onClick={() => post("/notifications/read-all")}>
          Mark all as read
        </Button>
      )}
      <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
        {notifications.map((n) => (
          <li key={n.id} className="flex items-start gap-3 p-4">
            <span
              aria-hidden
              className={`mt-1.5 size-2 shrink-0 rounded-full ${n.is_read ? "bg-transparent" : "bg-brand-600"}`}
            />
            <div className="min-w-0 flex-1">
              <p className={n.is_read ? "text-slate-700" : "font-medium"}>{n.title}</p>
              <p className="text-sm text-slate-600">{n.message}</p>
              <p className="mt-1 text-xs text-slate-500">{formatDate(n.created_at)}</p>
            </div>
            <div className="flex shrink-0 gap-2 text-sm">
              {n.link && (
                <Link href={n.link} className="text-brand-700 hover:underline" onClick={() => !n.is_read && post(`/notifications/${n.id}/read`)}>
                  Open
                </Link>
              )}
              {!n.is_read && (
                <button className="text-slate-500 hover:underline" onClick={() => post(`/notifications/${n.id}/read`)}>
                  Mark read
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
