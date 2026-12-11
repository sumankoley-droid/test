import type { Metadata } from "next";

import { BookingList } from "@/components/bookings/booking-list";
import { PageHeader } from "@/components/ui/card";
import { serverApi } from "@/lib/api/server";
import type { Booking, Page } from "@/types/api";

export const metadata: Metadata = { title: "My bookings" };

export default async function StudentBookingsPage() {
  const bookings = await serverApi<Page<Booking>>("/bookings?page_size=50");
  return (
    <>
      <PageHeader title="My bookings" description="Contact details appear once a teacher accepts." />
      <BookingList bookings={bookings.items} viewer="student" />
    </>
  );
}
