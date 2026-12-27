import type { Metadata } from "next";
import { Suspense } from "react";
import { Ask } from "@/components/ask/ask";
import { Loading } from "@/components/ui/feedback";

export const metadata: Metadata = { title: "Ask Affordly" };

export default function Page() {
  return (
    <Suspense fallback={<Loading what="the page" />}>
      <Ask />
    </Suspense>
  );
}
