import type { Metadata } from "next";
import { Suspense } from "react";
import { Transactions } from "@/components/transactions";
import { Loading } from "@/components/ui/feedback";

export const metadata: Metadata = { title: "Spending" };

export default function Page() {
  return (
    <Suspense fallback={<Loading what="your transactions" />}>
      <Transactions />
    </Suspense>
  );
}
