import type { Metadata } from "next";
import { Ask } from "@/components/ask/ask";

export const metadata: Metadata = { title: "Ask Affordly" };

export default function Page() {
  return <Ask />;
}
