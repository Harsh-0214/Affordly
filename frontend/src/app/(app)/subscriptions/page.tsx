import type { Metadata } from "next";
import { Subscriptions } from "@/components/subscriptions";

export const metadata: Metadata = { title: "Subscriptions" };

export default function Page() {
  return <Subscriptions />;
}
