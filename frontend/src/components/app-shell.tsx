"use client";

import { Dialog } from "radix-ui";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useApi, useForget } from "@/lib/hooks";
import { Logo } from "./logo";
import { ThemeToggle } from "./theme-toggle";
import { LoadFailed, Loading } from "./ui/feedback";
import { Icon, type IconName } from "./ui/icon";

type NavLink = { href: string; label: string; short?: string; icon: IconName };

const SETTINGS: NavLink = { href: "/settings", label: "Settings", icon: "settings" };

/** In the order a person uses them: bring money in, see where it goes, then plan. */
const GROUPS: { title?: string; links: NavLink[] }[] = [
  { links: [{ href: "/overview", label: "Overview", icon: "overview" }] },
  {
    title: "Add your money",
    links: [
      { href: "/import", label: "Import statements", short: "Import", icon: "import" },
      { href: "/accounts", label: "Accounts", icon: "accounts" },
    ],
  },
  {
    title: "See where it goes",
    links: [
      { href: "/spending", label: "Spending", icon: "spending" },
      { href: "/worth-it", label: "Worth it or waste?", icon: "scale" },
      { href: "/budget", label: "Budget", icon: "budget" },
    ],
  },
  {
    title: "Plan ahead",
    links: [
      { href: "/ask", label: "Ask Affordly", icon: "ask" },
      { href: "/afford", label: "Can I afford this?", short: "Afford it?", icon: "afford" },
      { href: "/goals", label: "Goals", icon: "goals" },
      { href: "/house", label: "House planner", icon: "house" },
    ],
  },
];
const ALL_LINKS = GROUPS.flatMap(({ links }) => links);

/** A phone has room for four. The rest are under More, in the same order. */
const TAB_HREFS = ["/overview", "/import", "/spending", "/afford"];
const TAB_LINKS = ALL_LINKS.filter(({ href }) => TAB_HREFS.includes(href));
const MORE_LINKS = [...ALL_LINKS.filter(({ href }) => !TAB_HREFS.includes(href)), SETTINGS];

// The highlight slides by these heights, so they must match the classes on the list.
const LINK_REM = 3;
const TITLE_REM = 2.5;

function highlightTop(pathname: string): number | null {
  let top = 0;
  for (const { title, links } of GROUPS) {
    if (title) top += TITLE_REM;
    const place = links.findIndex(({ href }) => href === pathname);
    if (place >= 0) return top + place * LINK_REM;
    top += links.length * LINK_REM;
  }
  return null;
}

const ROW = "relative flex min-h-12 w-full items-center gap-3.5 rounded-sm px-4 text-left";
const TAB = "relative flex min-h-14 w-full flex-col items-center justify-center gap-0.5";

function Tab({ icon, active, children }: { icon: IconName; active: boolean; children: string }) {
  return (
    <span className={`contents ${active ? "font-semibold text-accent" : "text-ink-soft"}`}>
      <Icon name={icon} className="size-6" />
      {children}
    </span>
  );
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

  const current = (href: string) => (pathname === href ? "page" : undefined);
  const row = ({ href, label, icon }: NavLink, close?: () => void) => (
    <li key={href}>
      <Link
        href={href}
        onClick={close}
        aria-current={current(href)}
        className={`${ROW} transition-colors ${
          pathname === href ? "font-semibold text-accent" : "text-ink-soft hover:text-ink"
        }`}
      >
        <Icon name={icon} />
        {label}
      </Link>
    </li>
  );
  const logOutButton = (
    <button
      type="button"
      onClick={logOut}
      className={`${ROW} text-ink-soft transition-colors hover:text-ink`}
    >
      <Icon name="exit" />
      {me?.is_demo ? "Leave the demo" : "Log out"}
    </button>
  );
  const themeToggle = (
    <ThemeToggle showLabel className={`${ROW} text-ink-soft transition-colors hover:text-ink`} />
  );
  const top = highlightTop(pathname);
  const tabPlace = TAB_LINKS.findIndex(({ href }) => href === pathname);
  const isUnderMore = MORE_LINKS.some(({ href }) => href === pathname);
  const tab = isUnderMore ? TAB_LINKS.length : tabPlace;

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[17rem_1fr]">
      <div className="hidden lg:block">
        <div className="sticky top-0 flex h-dvh flex-col gap-6 overflow-y-auto px-5 py-6">
          <Link href="/overview" className="self-start px-3">
            <Logo />
          </Link>
          <nav aria-label="Main" className="relative grow">
            {top !== null && (
              <span
                aria-hidden
                className="absolute inset-x-0 top-0 h-12 rounded-sm bg-surface transition-transform duration-300 ease-glide"
                style={{ transform: `translateY(${top}rem)` }}
              />
            )}
            {GROUPS.map(({ title, links }, index) => (
              <div key={index}>
                {title && (
                  <h2 className="flex h-10 items-end px-4 pb-1.5 text-sm font-normal tracking-normal text-ink-soft">
                    {title}
                  </h2>
                )}
                <ul>{links.map((link) => row(link))}</ul>
              </div>
            ))}
          </nav>
          <div>
            <ul className={pathname === SETTINGS.href ? "rounded-sm bg-surface" : ""}>
              {row(SETTINGS)}
            </ul>
            {themeToggle}
            {logOutButton}
          </div>
        </div>
      </div>

      <div className="min-w-0 pb-28 lg:pb-0">
        {me?.is_demo && (
          <p className="bg-night px-5 py-2.5 text-center text-sm text-white lg:mt-6 lg:mr-8 lg:rounded-full">
            <strong>Demo.</strong> Everything here is made up and disappears after a day.{" "}
            <Link
              href="/signup"
              className="font-semibold text-fresh underline underline-offset-4 focus-visible:outline-fresh"
            >
              Use your own numbers
            </Link>
          </p>
        )}
        <main id="main" className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
          {me ? (
            <div key={pathname}>{children}</div>
          ) : error && !signedOut ? (
            <LoadFailed error={error} retry={() => mutate()} />
          ) : (
            <Loading what="your account" />
          )}
        </main>
      </div>

      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-surface px-2 pt-1.5 pb-[max(0.375rem,env(safe-area-inset-bottom))] lg:hidden"
      >
        <div className="relative mx-auto max-w-lg">
          {tab >= 0 && (
            <span
              aria-hidden
              className="absolute inset-y-0 left-0 w-1/5 rounded-sm bg-mint transition-transform duration-300 ease-glide"
              style={{ transform: `translateX(${tab * 100}%)` }}
            />
          )}
          <ul className="grid grid-cols-5 text-xs">
            {TAB_LINKS.map(({ href, label, short, icon }) => (
              <li key={href}>
                <Link href={href} aria-current={current(href)} className={TAB}>
                  <Tab icon={icon} active={pathname === href}>
                    {short ?? label}
                  </Tab>
                </Link>
              </li>
            ))}
            <li>
              <Dialog.Root open={menuOpen} onOpenChange={setMenuOpen}>
                <Dialog.Trigger className={TAB}>
                  <Tab icon="more" active={tab === TAB_LINKS.length}>
                    More
                  </Tab>
                </Dialog.Trigger>
                <Dialog.Portal>
                  <Dialog.Overlay className="fixed inset-0 z-30 bg-black/60 data-[state=closed]:animate-fade-out data-[state=open]:animate-fade" />
                  <Dialog.Content
                    aria-describedby={undefined}
                    className="fixed inset-x-0 bottom-0 z-40 rounded-t-[2rem] bg-surface p-5 pb-8 data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in"
                  >
                    <div className="mb-3 flex items-center justify-between pl-4">
                      <Dialog.Title className="text-xl">More</Dialog.Title>
                      <Dialog.Close
                        aria-label="Close"
                        className="flex size-11 items-center justify-center rounded-full bg-canvas"
                      >
                        <Icon name="cross" />
                      </Dialog.Close>
                    </div>
                    <ul>
                      {MORE_LINKS.map((link) => row(link, () => setMenuOpen(false)))}
                      <li>{themeToggle}</li>
                      <li>{logOutButton}</li>
                    </ul>
                  </Dialog.Content>
                </Dialog.Portal>
              </Dialog.Root>
            </li>
          </ul>
        </div>
      </nav>
    </div>
  );
}
