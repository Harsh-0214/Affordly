"use client";

import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { longDate, money, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { Panel } from "./ui/page";

const SHOWN_FIRST = 6;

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
      title="Bills in the next 30 days"
      aside={<p className="figure font-bold">{money(upcoming.total_cents, { round: true })}</p>}
    >
      {bills.length === 0 ? (
        <p className="text-ink-soft">
          None that we know of. We spot repeating bills after about three months of statements.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {(showAll ? bills : bills.slice(0, SHOWN_FIRST)).map((bill) => (
            <li key={`${bill.name} ${bill.due}`} className="flex gap-4 py-2.5">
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
        Dates and amounts are our best guess from past bills. Something missing?{" "}
        <Link href="/accounts" className="underline underline-offset-4">
          Add a payment
        </Link>
        .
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
      className="on-night flex animate-rise flex-wrap items-center justify-between gap-x-10 gap-y-3 rounded-md bg-night p-5 text-white sm:px-6"
    >
      <div>
        <h2 id="safe" className="text-base font-normal tracking-normal">
          {safe && safe.cents < 0 ? "You are short by" : "Safe to spend"}
        </h2>
        <p className="mt-1 text-3xl font-bold">
          {safe ? (
            <mark className="figure rounded-[3px] bg-marker box-decoration-clone px-2 text-night">
              {money(Math.abs(safe.cents), { round: true })}
            </mark>
          ) : (
            "We need a few details"
          )}
        </p>
      </div>
      <p className="max-w-md">
        {safe ? (
          <>
            Until payday on {longDate(safe.next_payday)}, after your bills, usual spending, card
            debt and safety cushion.{" "}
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
