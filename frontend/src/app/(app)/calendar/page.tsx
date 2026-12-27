import type { Metadata } from "next";
import { BillCalendar } from "@/components/calendar/bill-calendar";

export const metadata: Metadata = { title: "Bill calendar" };

export default function Page() {
  return <BillCalendar />;
}
