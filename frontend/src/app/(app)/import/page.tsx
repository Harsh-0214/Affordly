import type { Metadata } from "next";
import { ImportFlow } from "@/components/import/import-flow";

export const metadata: Metadata = { title: "Import a statement" };

export default function Page() {
  return <ImportFlow />;
}
