import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/logo";

export default function AccountLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh">
      <header className="on-tarmac bg-tarmac px-5 py-4 text-white sm:px-8">
        <Link href="/" className="inline-block">
          <Logo />
        </Link>
      </header>
      <main id="main" className="mx-auto max-w-md px-5 py-10 sm:py-16">
        {children}
      </main>
    </div>
  );
}
