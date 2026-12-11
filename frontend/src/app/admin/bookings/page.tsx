import type { Metadata } from "next";

import { BookingList } from "@/components/bookings/booking-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { serverApi } from "@/lib/api/server";
import type { Booking, Page } from "@/types/api";

import { LinkTabs } from "@/components/ui/tabs";

export const metadata: Metadata = { title: "Bookings" };

const STATUSES = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "accepted", label: "Accepted" },
  { value: "completed", label: "Completed" },
  { value: "rejected", label: "Rejected" },
  { value: "cancelled", label: "Cancelled" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AdminBookingsPage({ searchParams }: Props) {
  const raw = await searchParams;
  const status = STATUSES.some((s) => s.value === raw.status) ? String(raw.status) : "all";
  const page = Math.max(1, Number(raw.page) || 1);
  const filter = status === "all" ? "" : `&status=${status}`;
  const bookings = await serverApi<Page<Booking>>(`/admin/bookings?page=${page}&page_size=20${filter}`);

  return (
    <>
      <PageHeader title="Bookings" />
      <LinkTabs basePath="/admin/bookings" current={status} options={STATUSES} />
      <BookingList bookings={bookings.items} viewer="admin" />
      <Pagination page={page} pageSize={20} total={bookings.total} basePath="/admin/bookings" params={{ status }} />
    </>
  );
}
