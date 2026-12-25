"use client";

import { Dialog } from "radix-ui";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useApi, useForget } from "@/lib/hooks";
import { Logo } from "./logo";
import { LoadFailed, Loading } from "./ui/feedback";

type NavLink = { href: string; label: string; short?: string };

const MAIN_LINKS: NavLink[] = [
  { href: "/overview", label: "Overview" },
  { href: "/spending", label: "Spending" },
  { href: "/afford", label: "Can I afford this?", short: "Afford it?" },
  { href: "/budget", label: "Budget" },
];
const MORE_LINKS: NavLink[] = [
  { href: "/goals", label: "Goals" },
  { href: "/house", label: "House planner" },
  { href: "/import", label: "Import a statement" },
  { href: "/settings", label: "Settings" },
];

function navClass(active: boolean, extra: string): string {
  return `${extra} flex items-center rounded-sm transition-colors ${
    active ? "bg-sign font-bold text-tarmac" : "text-white hover:bg-tarmac-soft"
  }`;
}

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const forget = useForget();
  const [menuOpen, setMenuOpen] = useState(false);
  const { data: me, error, mutate } = useApi<Schemas["Me"]>("/me");
  const signedOut = error?.status === 401;

  useEffect(() => {
    if (signedOut) router.replace("/login");
  }, [signedOut, router]);

  async function logOut() {
    await api("/auth/logout", "POST").catch(() => undefined);
    await forget();
    router.push("/");
  }

  const links = (items: NavLink[], extra: string, close?: () => void) =>
    items.map(({ href, label, short }) => (
      <li key={href}>
        <Link
          href={href}
          onClick={close}
          aria-current={pathname === href ? "page" : undefined}
          className={navClass(pathname === href, extra)}
        >
          {short ? (
            <>
              <span className="lg:hidden">{short}</span>
              <span className="hidden lg:inline">{label}</span>
            </>
          ) : (
            label
          )}
        </Link>
      </li>
    ));
  const logOutButton = (
    <button
      type="button"
      onClick={logOut}
      className="min-h-11 w-full rounded-sm px-3 text-left text-white hover:bg-tarmac-soft"
    >
      {me?.is_demo ? "Leave the demo" : "Log out"}
    </button>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_1fr]">
      <div className="on-tarmac hidden bg-tarmac text-white lg:block">
        <div className="sticky top-0 flex h-dvh flex-col gap-6 overflow-y-auto p-4">
          <Link href="/overview" className="px-3 pt-2">
            <Logo />
          </Link>
          <nav aria-label="Main" className="grow">
            <ul className="space-y-1">
              {links(MAIN_LINKS, "min-h-11 px-3")}
              <li aria-hidden className="centreline my-3 h-3 text-line-strong" />
              {links(MORE_LINKS, "min-h-11 px-3")}
            </ul>
          </nav>
          {logOutButton}
        </div>
      </div>

      <div className="min-w-0 pb-24 lg:pb-0">
        {me?.is_demo && (
          <p className="bg-sign px-5 py-2 text-sm text-tarmac sm:px-8">
            <strong>Demo.</strong> Everything here is made up and disappears after a day.{" "}
            <Link href="/signup" className="font-bold underline underline-offset-2">
              Use your own numbers
            </Link>
          </p>
        )}
        <main id="main" className="mx-auto max-w-6xl px-5 py-6 sm:px-8 sm:py-10">
          {me ? (
            children
          ) : error && !signedOut ? (
            <LoadFailed error={error} retry={() => mutate()} />
          ) : (
            <Loading what="your account" />
          )}
        </main>
      </div>

      <nav
        aria-label="Main"
        className="on-tarmac fixed inset-x-0 bottom-0 z-20 bg-tarmac pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        <ul className="mx-auto grid max-w-lg auto-cols-fr grid-flow-col gap-1 p-1.5 text-center text-[0.8125rem]">
          {links(MAIN_LINKS, "min-h-12 justify-center px-1 leading-tight")}
          <li>
            <Dialog.Root open={menuOpen} onOpenChange={setMenuOpen}>
              <Dialog.Trigger className={navClass(false, "min-h-12 w-full justify-center px-1")}>
                More
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Overlay className="fixed inset-0 z-30 bg-tarmac/60" />
                <Dialog.Content
                  aria-describedby={undefined}
                  className="on-tarmac fixed inset-x-0 bottom-0 z-40 bg-tarmac p-5 pb-8 text-white"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <Dialog.Title className="text-lg">More</Dialog.Title>
                    <Dialog.Close className="min-h-11 px-3 underline underline-offset-4">
                      Close
                    </Dialog.Close>
                  </div>
                  <ul className="space-y-1">
                    {links(MORE_LINKS, "min-h-12 px-3", () => setMenuOpen(false))}
                    <li>{logOutButton}</li>
                  </ul>
                </Dialog.Content>
              </Dialog.Portal>
            </Dialog.Root>
          </li>
        </ul>
      </nav>
    </div>
  );
}
