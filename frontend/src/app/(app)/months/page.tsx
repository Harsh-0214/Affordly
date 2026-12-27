import type { Metadata } from "next";
import { Months } from "@/components/months";

export const metadata: Metadata = { title: "Month by month" };

export default function Page() {
  return <Months />;
}
