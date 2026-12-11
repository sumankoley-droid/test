import type { Metadata } from "next";

import { BookingList } from "@/components/bookings/booking-list";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { Booking, Page } from "@/types/api";

export const metadata: Metadata = { title: "Booking requests" };

export default async function TeacherBookingsPage() {
  const bookings = await serverApi<Page<Booking>>("/bookings?page_size=50");
  return (
    <>
      <PageHeader title="Booking requests" description="Accept or decline new requests, and mark tuitions completed." />
      <BookingList bookings={bookings.items} viewer="teacher" />
    </>
  );
}
