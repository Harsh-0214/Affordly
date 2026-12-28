"use client";

import { Dialog } from "radix-ui";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useApi, useForget, useRefresh } from "@/lib/hooks";
import { forgetFiles } from "@/lib/guess-account";
import { useKeepPeriod } from "@/lib/period";
import { clearColour, matchColour, takeOldColour } from "@/lib/theme";
import { Logo } from "./logo";
import { QuickAdd } from "./quick-add";
import { ThemeToggle } from "./theme-toggle";
import { Button, buttonClass } from "./ui/button";
import { LoadFailed, Loading } from "./ui/feedback";
import { Icon, type IconName } from "./ui/icon";

type NavLink = { href: string; label: string; short?: string; icon: IconName };

const SETTINGS: NavLink = { href: "/settings", label: "Settings", icon: "settings" };

/** What you have, then what to do about it. */
const GROUPS: { title?: string; links: NavLink[] }[] = [
  {
    links: [
      { href: "/overview", label: "Overview", icon: "overview" },
      { href: "/months", label: "Month by month", short: "Months", icon: "months" },
      { href: "/spending", label: "Transactions", icon: "spending" },
      { href: "/accounts", label: "Accounts", icon: "accounts" },
      { href: "/investments", label: "Investments", icon: "invest" },
    ],
  },
  {
    title: "Plan",
    links: [
      { href: "/budget", label: "Budget", icon: "budget" },
      { href: "/calendar", label: "Bill calendar", icon: "calendar" },
      { href: "/subscriptions", label: "Subscriptions", icon: "repeat" },
      { href: "/goals", label: "Goals", icon: "goals" },
      { href: "/house", label: "House planner", icon: "house" },
    ],
  },
  {
    title: "Decide",
    links: [
      { href: "/worth-it", label: "Worth it or waste?", icon: "scale" },
      { href: "/afford", label: "Can I afford this?", icon: "afford" },
      { href: "/ask", label: "Ask Affordly", icon: "ask" },
      { href: "/learn", label: "Learn", icon: "learn" },
    ],
  },
];
const ALL_LINKS = GROUPS.flatMap(({ links }) => links);

/** A phone has room for three, beside Add and More. The rest are under More, in the same order. */
const TAB_HREFS = ["/overview", "/months", "/spending"];
const TAB_LINKS = ALL_LINKS.filter(({ href }) => TAB_HREFS.includes(href));
const MORE_LINKS = [...ALL_LINKS.filter(({ href }) => !TAB_HREFS.includes(href)), SETTINGS];

// The highlight slides by these heights, so they must match the classes on the list.
const LINK_REM = 2.5;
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

const ROW =
  "relative flex min-h-11 lg:min-h-10 w-full items-center gap-3 rounded-full px-4 text-left";
const TAB = "relative flex min-h-14 w-full flex-col items-center justify-center gap-0.5";

function Tab({ icon, active, children }: { icon: IconName; active: boolean; children: string }) {
  return (
    <span className={`contents ${active ? "font-semibold text-marker" : "text-white/80"}`}>
      <Icon name={icon} className="size-6" />
      {children}
    </span>
  );
}

/** The two ways in: files, and typing. */
function AddButtons({ onEntry }: { onEntry: () => void }) {
  return (
    <div className="grid gap-2">
      <Link href="/import" className={buttonClass("primary")}>
        <Icon name="import" />
        Import files
      </Link>
      <Button look="secondary" onClick={onEntry}>
        <Icon name="plus" />
        Add a transaction
      </Button>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  // A lesson belongs to Learn and a recap to the months, and so on, so their links stay lit.
  const [, first] = pathname.split("/");
  const section = { recap: "/months", week: "/overview" }[first ?? ""] ?? `/${first}`;
  const forget = useForget();
  const refresh = useRefresh();
  const [menuOpen, setMenuOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const keepPeriod = useKeepPeriod();
  const { data: me, error, mutate } = useApi<Schemas["Me"]>("/me");
  const signedOut = error?.status === 401;
  const isIn = Boolean(me);

  useEffect(() => {
    if (!signedOut) return;
    clearColour();
    router.replace("/login");
  }, [signedOut, router]);

  // The app icon on a phone has a shortcut that goes straight to adding something.
  const asked = useSearchParams().has("add");
  const stopAdding = () => {
    setAdding(false);
    if (asked) router.replace(pathname);
  };

  // Prices move while nobody is looking, so catch up once each time the app opens.
  const caughtUp = useRef(false);
  useEffect(() => {
    if (!isIn || caughtUp.current) return;
    caughtUp.current = true;
    api<Schemas["PricesRead"]>("/investments/prices", "POST")
      .then(({ updated }) => (updated > 0 ? refresh() : undefined))
      .catch(() => undefined); // The last known prices are still there.
  }, [isIn, refresh]);

  const colour = me?.app_colour;
  useEffect(() => {
    if (colour === undefined) return;
    const old = takeOldColour();
    if (old && !colour) {
      void api("/me", "PATCH", { app_colour: old }).then(() => mutate());
    } else {
      matchColour(colour);
    }
  }, [colour, mutate]);

  async function logOut() {
    await api("/auth/logout", "POST").catch(() => undefined);
    await forget();
    forgetFiles();
    router.push("/");
  }

  const current = (href: string) =>
    pathname === href ? "page" : section === href ? "true" : undefined;
  const row = ({ href, label, icon }: NavLink, close?: () => void) => (
    <li key={href}>
      <Link
        href={keepPeriod(href)}
        onClick={close}
        aria-current={current(href)}
        className={`${ROW} transition-colors ${
          section === href
            ? `font-semibold text-on-action ${close ? "bg-action" : ""}`
            : "text-ink-soft hover:text-ink"
        }`}
      >
        <Icon name={icon} />
        {label}
      </Link>
    </li>
  );
  const tabItem = ({ href, label, short, icon }: NavLink) => (
    <li key={href}>
      <Link href={keepPeriod(href)} aria-current={current(href)} className={TAB}>
        <Tab icon={icon} active={section === href}>
          {short ?? label}
        </Tab>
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
  const top = highlightTop(section);
  const tabPlace = TAB_LINKS.findIndex(({ href }) => href === pathname);
  const isUnderMore = MORE_LINKS.some(({ href }) => href === pathname);
  // Add sits in the middle, so everything after it moves over by one.
  const tab = isUnderMore
    ? 4
    : tabPlace < 0
      ? section === "/import"
        ? 2
        : -1
      : tabPlace + Number(tabPlace > 1);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[17rem_minmax(0,1fr)]">
      <div className="hidden lg:block">
        <div className="sticky top-0 flex h-dvh flex-col gap-4 overflow-y-auto px-4 py-4">
          <Link href="/overview" className="self-start px-2">
            <Logo />
          </Link>
          <AddButtons onEntry={() => setAdding(true)} />
          <nav aria-label="Main" className="relative grow">
            {top !== null && (
              <span
                aria-hidden
                className="absolute inset-x-0 top-0 h-10 rounded-full bg-action transition-transform duration-250 ease-glide"
                style={{ transform: `translateY(${top}rem)` }}
              />
            )}
            {GROUPS.map(({ title, links }, index) => (
              <div key={index}>
                {title && (
                  <h2 className="flex h-10 items-end px-4 pb-1.5 text-sm font-semibold tracking-normal text-ink">
                    {title}
                  </h2>
                )}
                <ul>{links.map((link) => row(link))}</ul>
              </div>
            ))}
          </nav>
          <div>
            <ul className={section === SETTINGS.href ? "rounded-full bg-action" : ""}>
              {row(SETTINGS)}
            </ul>
            {themeToggle}
            {logOutButton}
          </div>
        </div>
      </div>

      <div className="min-w-0 pb-32 lg:pb-0">
        {me?.is_demo && (
          <p className="px-5 pt-4 text-sm text-ink-soft sm:px-9 lg:pl-5">
            <strong className="text-ink">Demo.</strong> Everything here is made up and disappears
            after a day.{" "}
            <Link href="/signup" className="font-semibold text-accent underline underline-offset-4">
              Use your own numbers
            </Link>
          </p>
        )}
        <main id="main" className="px-4 py-5 sm:px-8 lg:pl-4">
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
        className="on-night fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-20 mx-auto max-w-lg rounded-md bg-night p-1.5 shadow-[0_8px_28px_rgb(0_0_0/0.28)] lg:hidden"
      >
        <div className="relative mx-auto max-w-lg">
          {tab >= 0 && (
            <span
              aria-hidden
              className="absolute inset-y-0 left-0 w-1/5 rounded-[18px] bg-white/10 transition-transform duration-250 ease-glide"
              style={{ transform: `translateX(${tab * 100}%)` }}
            />
          )}
          <ul className="grid grid-cols-5 text-xs">
            {TAB_LINKS.slice(0, 2).map(tabItem)}
            <li>
              <button type="button" className={TAB} onClick={() => setAdding(true)}>
                <span className="contents font-semibold text-white">
                  <span className="flex size-7 items-center justify-center rounded-full bg-marker text-on-slab">
                    <Icon name="plus" className="size-5" />
                  </span>
                  Add
                </span>
              </button>
            </li>
            {TAB_LINKS.slice(2).map(tabItem)}
            <li>
              <Dialog.Root open={menuOpen} onOpenChange={setMenuOpen}>
                <Dialog.Trigger className={TAB}>
                  <Tab icon="more" active={tab === 4}>
                    More
                  </Tab>
                </Dialog.Trigger>
                <Dialog.Portal>
                  <Dialog.Overlay className="fixed inset-0 z-30 bg-black/60 data-[state=closed]:animate-fade-out data-[state=open]:animate-fade" />
                  <Dialog.Content
                    aria-describedby={undefined}
                    className="fixed inset-x-0 bottom-0 z-40 max-h-[92dvh] overflow-y-auto rounded-t-md bg-surface p-4 pb-8 data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in"
                  >
                    <div className="mb-3 flex items-center justify-between pl-4">
                      <Dialog.Title className="text-xl">More</Dialog.Title>
                      <Dialog.Close
                        aria-label="Close"
                        className="flex size-11 items-center justify-center rounded-sm bg-canvas"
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
      {isIn && (adding || asked) && <QuickAdd close={stopAdding} />}
    </div>
  );
}
