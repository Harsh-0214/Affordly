import type { Metadata } from "next";
import { WorthIt } from "@/components/worth-it";

export const metadata: Metadata = { title: "Worth it or waste?" };

export default function Page() {
  return <WorthIt />;
}
