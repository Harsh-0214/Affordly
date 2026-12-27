import type { Metadata } from "next";
import { Suspense } from "react";
import { Overview } from "@/components/overview";
import { Loading } from "@/components/ui/feedback";

export const metadata: Metadata = { title: "Overview" };

export default function Page() {
  return (
    <Suspense fallback={<Loading what="your overview" />}>
      <Overview />
    </Suspense>
  );
}
