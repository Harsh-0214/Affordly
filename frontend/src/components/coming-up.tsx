"use client";

import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { longDate, money, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { Panel } from "./ui/page";

const SHOWN_FIRST = 4;

export function useUpcoming() {
  return useApi<Schemas["Upcoming"]>("/upcoming");
}

export function ComingUp() {
  const upcoming = useUpcoming().data;
  const [showAll, setShowAll] = useState(false);
  if (!upcoming) return null;
  const { bills } = upcoming;
  return (
    <Panel
      title="Coming bills"
      aside={
        <p className="text-ink-soft">
          <strong className="figure text-ink">
            {money(upcoming.total_cents, { round: true })}
          </strong>{" "}
          in 30 days
        </p>
      }
    >
      {bills.length === 0 ? (
        <p className="text-ink-soft">
          None that we know of. We spot repeating bills after about three months of statements.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {(showAll ? bills : bills.slice(0, SHOWN_FIRST)).map((bill) => (
            <li key={`${bill.name} ${bill.due}`} className="flex gap-4 py-3">
              <span className="w-14 shrink-0 text-ink-soft">{shortDate(bill.due)}</span>
              <span className="min-w-0 grow break-words">
                {bill.is_estimate ? readable(bill.name) : bill.name}
              </span>
              <span className="figure shrink-0 font-bold">{money(bill.amount_cents)}</span>
            </li>
          ))}
        </ul>
      )}
      {bills.length > SHOWN_FIRST && (
        <Button look="quiet" className="mt-2 px-0!" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show all ${bills.length} bills`}
        </Button>
      )}
      <p className="mt-3 text-sm text-ink-soft">
        Dates and amounts are our best guess from past bills.{" "}
        <Link href="/calendar" className="underline underline-offset-4">
          See them on a calendar
        </Link>
        , or add one we missed there.
      </p>
    </Panel>
  );
}

/** The one number to check before buying something. */
export function SafeToSpend() {
  const upcoming = useUpcoming().data;
  if (!upcoming) return null;
  const { safe } = upcoming;
  return (
    <section
      aria-labelledby="safe"
      className="on-night flex animate-rise flex-col justify-between gap-6 rounded-md bg-night p-5 text-white sm:p-7"
    >
      <div>
        <h2 id="safe" className="card-title">
          {safe && safe.cents < 0 ? "You are short by" : "Safe to spend"}
        </h2>
        <p className="mt-3 text-3xl font-bold">
          {safe ? (
            <span className="display figure text-6xl text-marker">
              {money(Math.abs(safe.cents), { round: true })}
            </span>
          ) : (
            "We need a few details"
          )}
        </p>
      </div>
      <p className="max-w-prose text-white/80">
        {safe ? (
          <>
            {safe.next_payday
              ? `Until payday on ${longDate(safe.next_payday)}`
              : `For the next 30 days, until ${longDate(safe.through)}`}
            , after your bills, usual spending, card debt and safety cushion.{" "}
          </>
        ) : (
          "Tell us your pay and balances to see what you can spend without worrying. "
        )}
        <Link href="/afford" className="font-semibold text-marker underline underline-offset-4">
          {safe ? "Can I afford something?" : "Add my details"}
        </Link>
      </p>
    </section>
  );
}
