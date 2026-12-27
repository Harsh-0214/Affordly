"use client";

import { useState } from "react";
import type { MoneyGroup } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { money, monthAndYear } from "@/lib/format";
import { Button } from "../ui/button";
import { Panel } from "../ui/page";
import { monthSummary } from "./words";

const SHOWN_FIRST = 6;
const round = (cents: number) => money(cents, { round: true });

/** Everything in and out, transfers too, so each month's change matches the balance. */
export function MonthTable({
  account,
  group,
}: {
  account: Schemas["AccountDetailRead"];
  group: MoneyGroup;
}) {
  const [showAll, setShowAll] = useState(false);
  const { months, is_owed: owed } = account;
  const shown = showAll ? months : months.slice(0, SHOWN_FIRST);
  const biggest = Math.max(1, ...shown.flatMap((month) => [month.in_cents, month.out_cents]));
  return (
    <Panel
      title={
        owed ? "Payments and purchases" : `${group.inLabel} and ${group.outLabel.toLowerCase()}`
      }
    >
      <p className="-mt-2 mb-4 text-ink-soft">{monthSummary(group.id, months)}</p>
      <table className="w-full text-right">
        <thead className="align-bottom text-sm text-ink-soft">
          <tr>
            <th scope="col" className="pb-2 text-left font-normal">
              Month
            </th>
            <th aria-hidden className="hidden w-1/4 sm:max-xl:table-cell 2xl:table-cell" />
            <th scope="col" className="pb-2 pl-2 font-normal">
              {group.inLabel}
            </th>
            <th scope="col" className="pb-2 pl-2 font-normal">
              {group.outLabel}
            </th>
            <th scope="col" className="pb-2 pl-2 font-normal">
              {owed ? "Change in what you owe" : "Change"}
            </th>
          </tr>
        </thead>
        <tbody className="figure divide-y divide-line">
          {shown.map((month) => {
            const change = (month.in_cents - month.out_cents) * (owed ? -1 : 1);
            const good = owed ? change < 0 : change > 0;
            return (
              <tr key={month.month}>
                <th scope="row" className="py-3 text-left font-semibold">
                  {monthAndYear(month.month)}
                </th>
                <td aria-hidden className="hidden pl-4 sm:max-xl:table-cell 2xl:table-cell">
                  {[
                    { cents: month.in_cents, colour: "bg-in" },
                    { cents: month.out_cents, colour: "bg-out" },
                  ]
                    .filter(({ cents }) => cents > 0)
                    .map(({ cents, colour }) => (
                      <span
                        key={colour}
                        className={`my-1 block h-1.5 rounded-full ${colour}`}
                        style={{ width: `${(cents / biggest) * 100}%` }}
                      />
                    ))}
                </td>
                <td className="py-3 pl-2">{round(month.in_cents)}</td>
                <td className="py-3 pl-2">{round(month.out_cents)}</td>
                <td className={`py-3 pl-2 font-bold ${good ? "text-go" : ""}`}>
                  {change > 0 && "+"}
                  {round(change)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {months.length > SHOWN_FIRST && (
        <Button look="quiet" className="mt-2 px-0!" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show all ${months.length} months`}
        </Button>
      )}
    </Panel>
  );
}
