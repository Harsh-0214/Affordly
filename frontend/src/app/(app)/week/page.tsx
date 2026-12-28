import type { Metadata } from "next";
import { Week } from "@/components/week";

export const metadata: Metadata = { title: "Your week" };

export default function Page() {
  return <Week />;
}
