import type { Metadata } from "next";
import { Accounts } from "@/components/accounts/accounts";

export const metadata: Metadata = { title: "Accounts and payments" };

export default function Page() {
  return <Accounts />;
}
