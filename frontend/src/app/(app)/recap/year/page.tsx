import type { Metadata } from "next";
import { YearRecap } from "@/components/year-recap";

export const metadata: Metadata = { title: "How your year went" };

export default function Page() {
  return <YearRecap />;
}
