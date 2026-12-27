import type { Metadata } from "next";
import { Recap } from "@/components/recap";

export const metadata: Metadata = { title: "How your month went" };

export default function Page() {
  return <Recap />;
}
