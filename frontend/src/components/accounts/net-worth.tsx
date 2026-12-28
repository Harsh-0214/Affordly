"use client";

import type { Schemas } from "@/lib/api";
import { money, nearDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Panel } from "../ui/page";
import { BalanceChart } from "./balance-chart";

function names(list: string[]): string {
  return new Intl.ListFormat("en-CA").format(list);
}

/** One line for everything: what is owned minus what is owed. */
export function NetWorth() {
  const { data } = useApi<Schemas["NetWorthResponse"]>("/accounts/net-worth");
  const worth = data?.net_worth;
  if (!worth) return null;
  const { points, change_cents: change, lately_cents: lately, assumed } = worth;
  const since = nearDate(points[0]!.day);
  return (
    <Panel
      title="Everything you own, minus what you owe"
      aside={
        <p>
          <strong className={change >= 0 ? "text-go" : ""}>
            {change >= 0 ? "Up" : "Down"}{" "}
            <span className="figure">{money(Math.abs(change), { round: true })}</span>
          </strong>{" "}
          <span className="text-ink-soft">since {since}</span>
        </p>
      }
      className="mb-6"
    >
      <BalanceChart history={{ known: [], lines: [points] }} what="Net worth, week by week" />
      <p className="mt-4 max-w-prose text-sm text-ink-soft">
        {lately !== null &&
          (lately >= 0
            ? `Up ${money(lately, { round: true })} in the last month. This is the number that matters most, and it's going the right way. `
            : `Down ${money(-lately, { round: true })} in the last month. One month is only one month: look at the whole line. `)}
        {assumed.length > 0 &&
          `We don't know what ${names(assumed)} held at the start, so we count the first balance we have. Add an older balance to make the line truer.`}
      </p>
    </Panel>
  );
}
