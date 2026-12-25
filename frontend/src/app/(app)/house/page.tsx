import type { Metadata } from "next";
import { House } from "@/components/house/house";

export const metadata: Metadata = { title: "House planner" };

export default function Page() {
  return <House />;
}
