"use client";

import Link from "next/link";
import { MONEY_GROUPS } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export function useAccounts() {
  return useApi<Schemas["AccountList"]>("/accounts");
}

/** Everyday money, savings and debts, kept apart. */
export function MoneyNow() {
  const accounts = useAccounts().data?.accounts;
  if (!accounts) return null;
  return (
    <section aria-label="Your money today">
      <ul className="grid gap-4 sm:grid-cols-3">
        {MONEY_GROUPS.map(({ id, title, kinds }) => {
          const known = accounts.filter(
            (account) => kinds.includes(account.kind) && account.balance_cents !== null,
          );
          const total = known.reduce((sum, account) => sum + (account.balance_cents ?? 0), 0);
          return (
            <li key={id}>
              <Link
                href="/accounts"
                className="flex h-full items-baseline justify-between gap-3 rounded-md border border-line bg-surface px-5 py-3.5 transition-colors hover:bg-tint sm:block"
              >
                <span className="block text-sm text-ink-soft">{title}</span>
                {known.length === 0 ? (
                  <span className="font-semibold underline underline-offset-4">Add a balance</span>
                ) : (
                  <span className="figure text-xl font-bold">
                    {money(total)}
                    {id === "owed" && <span className="font-normal text-ink-soft"> owed</span>}
                  </span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
