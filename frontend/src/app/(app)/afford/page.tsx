import type { Metadata } from "next";
import { Afford } from "@/components/afford/afford";

export const metadata: Metadata = { title: "Can I afford this?" };

export default function Page() {
  return <Afford />;
}
