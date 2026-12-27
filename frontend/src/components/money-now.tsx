"use client";

import Link from "next/link";
import { type GroupId, MONEY_GROUPS } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Icon, type IconName } from "./ui/icon";

const ICONS: Record<GroupId, IconName> = { everyday: "accounts", savings: "savings", owed: "card" };

export function useAccounts() {
  return useApi<Schemas["AccountList"]>("/accounts");
}

/** Everyday money, savings and debts, kept apart. */
export function MoneyNow() {
  const accounts = useAccounts().data?.accounts;
  if (!accounts) return null;
  return (
    <section
      aria-label="Your money today"
      className="flex animate-rise flex-col justify-center rounded-md bg-surface px-2 py-3 sm:px-3"
    >
      <ul>
        {MONEY_GROUPS.map(({ id, title, kinds }) => {
          const known = accounts.filter(
            (account) => kinds.includes(account.kind) && account.balance_cents !== null,
          );
          const total = known.reduce((sum, account) => sum + (account.balance_cents ?? 0), 0);
          return (
            <li key={id}>
              <Link
                href="/accounts"
                className="flex min-h-17 items-center gap-4 rounded-sm px-3 py-2 transition-colors hover:bg-canvas sm:px-4"
              >
                <span
                  aria-hidden
                  className="flex size-11 shrink-0 items-center justify-center rounded-sm bg-tint text-accent"
                >
                  <Icon name={ICONS[id]} />
                </span>
                <span className="min-w-0 grow font-semibold">{title}</span>
                {known.length === 0 ? (
                  <span className="font-semibold underline underline-offset-4">Add a balance</span>
                ) : (
                  <span className="figure text-right text-xl font-bold">
                    {money(total)}
                    {id === "owed" && (
                      <span className="text-base font-normal text-ink-soft"> owed</span>
                    )}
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
