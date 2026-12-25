import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";

export default function AccountLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh bg-linear-to-b from-mint to-canvas to-60%">
      <header className="flex items-center justify-between px-5 py-5 sm:px-8">
        <Link href="/" className="inline-block">
          <Logo />
        </Link>
        <ThemeToggle className="flex size-11 items-center justify-center rounded-full transition-colors hover:bg-surface" />
      </header>
      <main id="main" className="mx-auto max-w-md px-5 py-10 sm:py-16">
        {children}
      </main>
    </div>
  );
}
