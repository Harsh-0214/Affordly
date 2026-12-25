"use client";

import Link from "next/link";
import { useState } from "react";
import { type Schemas } from "@/lib/api";
import { money, monthAndYear, monthName, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { CategoryTable } from "./category-table";
import { RecurringList } from "./recurring-list";
import { SpendingChart } from "./spending-chart";
import { Tips } from "./tips";
import { buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Disclaimer, PageHeader, Panel } from "./ui/page";
import { Rolling } from "./ui/rolling";

function previousMonth(month: string): string {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return number === 1 ? `${year - 1}-12` : `${year}-${String(number - 1).padStart(2, "0")}`;
}

function Headline({ comparison }: { comparison: Schemas["ComparisonRead"] }) {
  const month = monthName(comparison.month);
  const change = comparison.current_cents - comparison.previous_cents;
  const before = monthName(previousMonth(comparison.month));
  return (
    <div className="animate-rise">
      <h1 className="text-5xl sm:text-6xl lg:text-7xl">
        <span className="block text-2xl tracking-tight text-ink-soft sm:text-3xl">You spent </span>
        <Rolling text={money(comparison.current_cents, { round: true })} />
        <span className="mt-1 block text-2xl tracking-tight sm:text-3xl">
          {comparison.is_partial ? ` so far in ${month}` : ` in ${month}`}
        </span>
      </h1>
      {comparison.has_previous && (
        <p className="mt-3 text-lg text-ink-soft">
          {Math.abs(change) < 100 ? (
            "About the same as "
          ) : (
            <>
              That is{" "}
              <strong className="text-ink">
                {money(Math.abs(change), { round: true })} {change > 0 ? "more" : "less"}
              </strong>{" "}
              than{" "}
            </>
          )}
          {comparison.is_partial ? `the first ${comparison.through_day} days of ${before}` : before}
          .
        </p>
      )}
    </div>
  );
}

export function Overview() {
  const [month, setMonth] = useState<string>();
  const { data, error, mutate } = useApi<Schemas["OverviewResponse"]>(
    `/insights/overview${month ? `?month=${month}` : ""}`,
  );
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your overview" />;
  if (!data.insights) {
    return (
      <>
        <PageHeader title="Welcome to Affordly" />
        <EmptyState
          title="Start with one bank statement"
          action={
            <Link href="/import" className={buttonClass()}>
              Import a statement
            </Link>
          }
        >
          <p>
            Download a CSV or PDF statement from your bank or credit card website, then bring it
            here. Three months or more works best. You will see your spending right away.
          </p>
        </EmptyState>
      </>
    );
  }

  const { insights } = data;
  const { comparison } = insights;
  const before = monthName(previousMonth(comparison.month));
  return (
    <>
      <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
        <Headline comparison={comparison} />
        <label className="flex items-center gap-2 text-sm">
          Month
          <select
            value={comparison.month}
            onChange={(event) => setMonth(event.target.value)}
            className="chevron min-h-11 rounded-full border border-line-strong bg-surface px-4"
          >
            {insights.months.map((value) => (
              <option key={value} value={value}>
                {monthAndYear(value)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <SpendingChart key={comparison.month} comparison={comparison} before={before} />

      {insights.unsorted_count > 0 && (
        <p className="mb-6 rounded-sm bg-surface px-5 py-4">
          {plural(insights.unsorted_count, "purchase")} could not be sorted.{" "}
          <Link
            href="/spending?category=uncategorized"
            className="font-bold underline underline-offset-4"
          >
            Sort them now
          </Link>
        </p>
      )}

      <Tips tips={insights.tips} />

      <div className="stagger grid items-start gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Panel
          title="Where it went"
          aside={
            comparison.has_previous && (
              <p className="flex items-center gap-2 text-sm text-ink-soft">
                <span aria-hidden className="inline-block h-4 w-0.5 rounded-full bg-ink" />
                {before}
                {comparison.is_partial && `, first ${comparison.through_day} days`}
              </p>
            )
          }
        >
          <CategoryTable comparison={comparison} before={before} />
        </Panel>
        <Panel
          title="Charges that repeat"
          aside={
            <p className="text-sm">
              <span className="figure font-bold">{money(insights.recurring_monthly_cents)}</span> a
              month
            </p>
          }
        >
          <RecurringList charges={insights.recurring} />
        </Panel>
      </div>
      <Disclaimer />
    </>
  );
}
