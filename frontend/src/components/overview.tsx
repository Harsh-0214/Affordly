"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";
import { type Schemas } from "@/lib/api";
import { money, monthAndYear, monthName, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { type Part, USUAL_LAYOUT } from "@/lib/layout";
import { ALL, previousMonth, useMonths, usePeriod } from "@/lib/period";
import { ComingUp, SafeToSpend, useUpcoming } from "./coming-up";
import { Customize } from "./customize";
import { FlowChart } from "./flow-chart";
import { Kept } from "./kept";
import { MoneyNow, useAccounts } from "./money-now";
import { AllCategories, GoalsPart, InvestmentsPart } from "./overview-parts";
import { PeriodBar } from "./period-bar";
import { SpendingChart } from "./spending-chart";
import { Tips } from "./tips";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Icon } from "./ui/icon";
import { Disclaimer, PageHeader, Panel } from "./ui/page";
import { Rolling } from "./ui/rolling";
import { WhereItWent } from "./where-it-went";

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

function Title({ cents, when, children }: { cents: number; when: string; children: ReactNode }) {
  return (
    <div className="animate-rise">
      <h1 className="text-5xl sm:text-6xl">
        <span className="mb-1 block text-lg tracking-normal text-ink-soft">You spent </span>
        <Rolling text={money(cents, { round: true })} />
        <span className="mt-1.5 block text-lg tracking-normal"> {when}</span>
      </h1>
      <div className="mt-2 text-ink-soft">{children}</div>
    </div>
  );
}

/** The three figures at the bottom of every spreadsheet: in, out, and what was left. */
function Totals({ came, went }: { came: number; went: number }) {
  const kept = came - went;
  return (
    <dl className="grid animate-rise grid-cols-3 divide-x divide-line rounded-md border border-line bg-surface">
      {[
        { label: "Money in", cents: came, tone: "text-go" },
        { label: "Money out", cents: went, tone: "" },
        {
          label: kept < 0 ? "Overspent" : "Kept",
          cents: Math.abs(kept),
          tone: kept < 0 ? "text-stop" : "",
        },
      ].map(({ label, cents, tone }) => (
        <div key={label} className="px-3 py-3.5 sm:px-6">
          <dt className="text-sm text-ink-soft">{label}</dt>
          <dd className={`figure text-lg font-bold sm:text-2xl ${tone}`}>
            {money(cents, { round: true })}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function MonthTitle({ comparison }: { comparison: Schemas["ComparisonRead"] }) {
  const month = monthName(comparison.month);
  const change = comparison.current_cents - comparison.previous_cents;
  const before = monthName(previousMonth(comparison.month));
  return (
    <Title
      cents={comparison.current_cents}
      when={comparison.is_partial ? `so far in ${month}` : `in ${month}`}
    >
      {comparison.has_previous && (
        <p>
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
    </Title>
  );
}

function AllTitle({ grid }: { grid: Schemas["MonthGridRead"] }) {
  const total = sum(grid.out_cents);
  return (
    <Title cents={total} when={`since ${monthAndYear(grid.months[0]!)}`}>
      <p>
        That is about{" "}
        <strong className="text-ink">
          {money(total / grid.months.length, { round: true })} a month
        </strong>{" "}
        over {plural(grid.months.length, "month")}.
      </p>
    </Title>
  );
}

const WIDE: Part[] = ["noticed", "safe", "balances"];

export function Overview() {
  const [period, pick] = usePeriod();
  const [customizing, setCustomizing] = useState(false);
  const everything = period === ALL;
  const { data, error, mutate } = useApi<Schemas["OverviewResponse"]>(
    `/insights/overview${period && !everything ? `?month=${encodeURIComponent(period)}` : ""}`,
  );
  const months = useMonths();
  const me = useApi<Schemas["Me"]>("/me").data;
  const extras = [useUpcoming(), useAccounts()];
  const failed = error ?? months.error;
  if (failed) return <LoadFailed error={failed} retry={() => (mutate(), months.mutate())} />;
  // Shown all at once, so nothing jumps down the page while someone is reading.
  if (!data || !months.data || !me || extras.some((call) => !call.data && !call.error))
    return <Loading what="your overview" />;
  if (!data.insights) {
    return (
      <>
        <PageHeader title="Welcome to Affordly" />
        <EmptyState
          title="Start with your files"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <ol className="list-decimal space-y-1 pl-5">
            <li>Drop in statements from your bank and cards. Three months or more works best.</li>
            <li>Add a screenshot of your investments, if you have any.</li>
            <li>Come back here. Everything is sorted and added up for you.</li>
          </ol>
        </EmptyState>
      </>
    );
  }

  const { insights } = data;
  const { comparison } = insights;
  const grid = months.data;
  const before = monthName(previousMonth(comparison.month));
  const place = grid.months.indexOf(comparison.month);
  const layout = me.overview_layout ?? USUAL_LAYOUT;

  const parts: Record<Part, () => ReactNode> = {
    safe: () => <SafeToSpend />,
    balances: () => <MoneyNow />,
    noticed: () => <Tips tips={insights.tips} month={comparison.month} />,
    categories: () =>
      everything ? (
        <AllCategories grid={grid} />
      ) : (
        <Panel
          title={`Where it went in ${monthName(comparison.month)}`}
          aside={
            <Link
              href="/worth-it"
              className="text-sm font-semibold text-accent underline underline-offset-4"
            >
              Was it worth it?
            </Link>
          }
        >
          <WhereItWent
            key={comparison.month}
            comparison={comparison}
            before={
              comparison.is_partial
                ? `the first ${plural(comparison.through_day, "day")} of ${before}`
                : before
            }
          />
        </Panel>
      ),
    bills: () => <ComingUp />,
    chart: () =>
      everything ? (
        <Panel title="Money in and out by month">
          <FlowChart grid={grid} onPick={pick} />
        </Panel>
      ) : (
        <Panel title="How the month is adding up">
          <SpendingChart key={comparison.month} comparison={comparison} before={before} />
        </Panel>
      ),
    kept: () =>
      insights.history.length > 1 && (
        <Panel title="What you kept lately">
          <Kept history={insights.history.slice(-3)} />
        </Panel>
      ),
    investments: () => <InvestmentsPart />,
    goals: () => <GoalsPart />,
  };

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <PeriodBar months={grid.months} value={everything ? ALL : comparison.month} onPick={pick} />
        <Button look="quiet" className="px-2!" onClick={() => setCustomizing(true)}>
          <Icon name="layout" />
          Customize
        </Button>
      </div>
      <div className="mb-4 grid items-end gap-5 lg:grid-cols-2">
        {everything ? <AllTitle grid={grid} /> : <MonthTitle comparison={comparison} />}
        <Totals
          came={everything ? sum(grid.in_cents) : (grid.in_cents[place] ?? 0)}
          went={everything ? sum(grid.out_cents) : comparison.current_cents}
        />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {layout.map((part) => (
          <div
            key={part}
            className={`min-w-0 empty:hidden *:h-full ${WIDE.includes(part) ? "lg:col-span-2" : ""}`}
          >
            {parts[part]()}
          </div>
        ))}
      </div>
      <Disclaimer />
      {customizing && <Customize layout={layout} close={() => setCustomizing(false)} />}
    </>
  );
}
