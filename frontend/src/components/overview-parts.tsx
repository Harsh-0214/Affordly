"use client";

import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { lastDay } from "@/lib/portfolio/day";
import { Day } from "./investments/holding-list";
import { ChallengeLines } from "./goals/challenges";
import { Panel } from "./ui/page";
import { CategoryIcon } from "./ui/icon";
import { shade, ShareBar } from "./ui/shares";
import { ProgressBar } from "./ui/progress";

const MORE = "text-sm font-semibold text-accent underline underline-offset-4";

/** Each category added up over every month, with what a usual month looks like. */
export function AllCategories({ grid }: { grid: Schemas["MonthGridRead"] }) {
  const { label } = useCategories();
  const rows = grid.rows
    .map(({ category, cents }) => ({
      category,
      total: cents.reduce((sum, value) => sum + value, 0),
    }))
    .filter(({ total }) => total > 0);
  return (
    <Panel
      title="Where it all went"
      aside={
        <Link href="/months" className={MORE}>
          Compare months
        </Link>
      }
    >
      <ShareBar values={rows.map(({ total }) => total)} />
      <ul>
        {rows.slice(0, 8).map(({ category, total }, place) => (
          <li key={category} className="flex items-center gap-4 py-2">
            <CategoryIcon category={category} className={shade(place)} />
            <Link
              href={`/spending?category=${category}`}
              className="min-w-0 grow py-0.5 font-semibold break-words underline-offset-4 hover:underline"
            >
              {label(category)}
            </Link>
            <p className="shrink-0 text-right">
              <span className="figure block text-lg leading-tight font-bold">
                {money(total, { round: true })}
              </span>
              <span className="figure text-sm text-ink-soft">
                {money(total / grid.months.length, { round: true })} a month
              </span>
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export function InvestmentsPart() {
  const { data } = useApi<Schemas["Investments"]>("/investments");
  if (!data) return null;
  const holdings = data.accounts.flatMap((account) => account.holdings);
  const total = data.accounts.reduce((sum, { balance_cents: cents }) => sum + (cents ?? 0), 0);
  const move = lastDay(holdings);
  const biggest = holdings.toSorted((a, b) => b.value_cents - a.value_cents).slice(0, 4);
  return (
    <Panel
      title="Investments"
      aside={
        total > 0 && <p className="figure text-xl font-bold">{money(total, { round: true })}</p>
      }
    >
      {move && (
        <p className="-mt-4 mb-4">
          <Day move={move} />
        </p>
      )}
      {holdings.length === 0 ? (
        <p className="mb-2 text-ink-soft">
          Drop in a screenshot of Wealthsimple or another broker and we read the holdings from it.
        </p>
      ) : (
        <ul className="mb-3 divide-y divide-line">
          {biggest.map(({ symbol, name, value_cents: cents }, index) => (
            <li key={index} className="flex justify-between gap-4 py-2.5 first:pt-0">
              <span className="min-w-0 truncate">
                <strong>{symbol}</strong>{" "}
                {name.toUpperCase() !== symbol && <span className="text-ink-soft">{name}</span>}
              </span>
              <span className="figure font-bold">{money(cents, { round: true })}</span>
            </li>
          ))}
        </ul>
      )}
      <Link href="/investments" className={MORE}>
        {holdings.length === 0
          ? "Add my investments"
          : `See all ${plural(holdings.length, "holding")}`}
      </Link>
    </Panel>
  );
}

export function GoalsPart() {
  const { data } = useApi<Schemas["GoalList"]>("/goals");
  if (!data) return null;
  return (
    <Panel title="Goals">
      {data.goals.length === 0 ? (
        <p className="mb-2 text-ink-soft">
          No goals yet. Name one and see when you will get there.
        </p>
      ) : (
        <ul className="mb-3 space-y-4">
          {data.goals.slice(0, 4).map((goal) => (
            <li key={goal.id}>
              <div className="mb-1.5 flex justify-between gap-4">
                <span className="min-w-0 break-words">{goal.name}</span>
                <span className="figure shrink-0 text-ink-soft">
                  <strong className="text-ink">{money(goal.saved_cents, { round: true })}</strong>{" "}
                  of {money(goal.target_cents, { round: true })}
                </span>
              </div>
              <ProgressBar percent={Math.min(goal.percent, 100)} />
            </li>
          ))}
        </ul>
      )}
      <ChallengeLines />
      <Link href="/goals" className={MORE}>
        {data.goals.length === 0 ? "Start a goal" : "Open my goals"}
      </Link>
    </Panel>
  );
}
