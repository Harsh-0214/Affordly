"use client";

import Link from "next/link";
import { type GroupId, MONEY_GROUPS } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Icon, type IconName } from "./ui/icon";
import { Panel } from "./ui/page";

const ICONS: Record<GroupId, IconName> = { everyday: "accounts", savings: "savings", owed: "card" };

export function useAccounts() {
  return useApi<Schemas["AccountList"]>("/accounts");
}

/** Everyday money, savings and debts, kept apart. */
export function MoneyNow() {
  const accounts = useAccounts().data?.accounts;
  if (!accounts) return null;
  return (
    <Panel title="Your money today">
      <ul className="-mx-3 -mb-3">
        {MONEY_GROUPS.map(({ id, title, kinds }) => {
          const known = accounts.filter(
            (account) => kinds.includes(account.kind) && account.balance_cents !== null,
          );
          const total = known.reduce((sum, account) => sum + (account.balance_cents ?? 0), 0);
          return (
            <li key={id}>
              <Link
                href="/accounts"
                className="flex min-h-15 items-center gap-4 rounded-sm px-3 py-2 transition-colors hover:bg-canvas "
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
                  <span className="figure text-right text-lg font-bold">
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
    </Panel>
  );
}
