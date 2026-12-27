import type { Metadata } from "next";
import { SortShops } from "@/components/sort-shops";

export const metadata: Metadata = { title: "Sort the rest" };

export default function Page() {
  return <SortShops />;
}
