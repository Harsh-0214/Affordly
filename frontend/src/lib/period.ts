"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { Schemas } from "./api";
import { useApi } from "./hooks";

/** Everything at once, as it is written in the address. A month is written 2026-03. */
export const ALL = "all";

const PERIOD_PAGES = ["/overview", "/spending"];

/** Every month we know of, oldest first, with the totals of each category. */
export function useMonths() {
  return useApi<Schemas["MonthGridRead"]>("/insights/months");
}

/** The month being looked at lives in the address, so it survives a reload and can be shared. */
export function usePeriod(): [string | undefined, (period: string) => void] {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  function pick(period: string) {
    const next = new URLSearchParams(params);
    next.set("month", period);
    next.delete("page");
    router.replace(`${pathname}?${next}`, { scroll: false });
  }
  return [params.get("month") ?? undefined, pick];
}

/** Keeps the same month when going from one page about a month to another. */
export function useKeepPeriod(): (href: string) => string {
  const pathname = usePathname();
  const month = useSearchParams().get("month");
  return (href) =>
    month && PERIOD_PAGES.includes(pathname) && PERIOD_PAGES.includes(href)
      ? `${href}?month=${month}`
      : href;
}

export function previousMonth(month: string): string {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return number === 1 ? `${year - 1}-12` : `${year}-${String(number - 1).padStart(2, "0")}`;
}
