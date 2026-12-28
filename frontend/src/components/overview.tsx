"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";
import { type Schemas } from "@/lib/api";
import { money, monthAndYear, monthName, monthShort, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { type Part, USUAL_LAYOUT } from "@/lib/layout";
import { ALL, previousMonth, useMonths, usePeriod } from "@/lib/period";
import { ComingUp, SafeToSpend, useUpcoming } from "./coming-up";
import { Customize } from "./customize";
import { FlowChart } from "./flow-chart";
import { Kept } from "./kept";
import { MoneyNow, useAccounts } from "./money-now";
import { CardPaymentsNote } from "./card-payments-note";
import { PayNote, usePay } from "./pay-note";
import { AllCategories, GoalsPart, InvestmentsPart } from "./overview-parts";
import { MonthStrip } from "./month-strip";
import { PeriodBar } from "./period-bar";
import { RecapLink } from "./recap";
import { type Sides, SidesBar, SidesLegend, usePicture } from "./sides";
import { SpendingChart } from "./spending-chart";
import { Tips } from "./tips";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Icon } from "./ui/icon";
import { Disclaimer, PageHeader, Panel } from "./ui/page";
import { Rolling } from "./ui/rolling";
import { WeekLink, useWeek } from "./week";
import { WhereItWent } from "./where-it-went";
import { RateLink } from "./rate-shops";
import { WishLink } from "./wishes";

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

function Title({ cents, when, children }: { cents: number; when: string; children: ReactNode }) {
  return (
    <div>
      <h1>
        <span className="block text-lg font-semibold tracking-normal [font-stretch:100%]">
          You spent{" "}
        </span>
        <span className="display mt-2 block pb-[0.09em] text-[clamp(3.75rem,8.5vw,7.5rem)]">
          <Rolling text={money(cents, { round: true })} />
        </span>
        <span className="mt-2 block text-lg font-semibold tracking-normal [font-stretch:100%]">
          {" "}
          {when}
        </span>
      </h1>
      <div className="mt-1 text-on-slab-soft">{children}</div>
    </div>
  );
}

/** What came in against what went out, and what was left. */
function Totals({ came, went, sides }: { came: number; went: number; sides?: Sides }) {
  const kept = came - went;
  const top = Math.max(came, went, 1);
  // Without a single answer there is nothing to tell apart yet.
  const felt = sides && (sides.good_cents > 0 || sides.bad_cents > 0) ? sides : undefined;
  return (
    <Panel title="In and out" className="flex flex-col [animation-delay:60ms]">
      <dl className="flex grow flex-col gap-7">
        {[
          { label: "Money in", cents: came, tone: "bg-in" },
          { label: "Money out", cents: went, tone: "bg-out", sides: felt },
        ].map(({ label, cents, tone, sides: split }) => (
          <div key={label}>
            <dt className="font-semibold">{label}</dt>
            <dd className="figure mt-0.5 mb-3 text-3xl font-bold tracking-tight">
              {money(cents, { round: true })}
            </dd>
            <dd>
              {split ? (
                <Link href="/worth-it" className="block rounded-sm hover:opacity-85">
                  <SidesBar sides={split} top={top} className="h-4 lg:h-7" />
                  <SidesLegend sides={split} className="mt-3" />
                </Link>
              ) : (
                <span aria-hidden className="block h-4 overflow-hidden lg:h-7 rounded-full bg-well">
                  <span
                    className={`block h-full animate-grow rounded-full ${tone}`}
                    style={{ width: `${(Math.max(cents, 0) / top) * 100}%` }}
                  />
                </span>
              )}
            </dd>
          </div>
        ))}
        <div className="mt-auto flex items-baseline justify-between gap-4 border-t border-line pt-5">
          <dt className="font-semibold">{kept < 0 ? "Overspent" : "Kept"}</dt>
          <dd className={`display figure text-4xl ${kept < 0 ? "text-stop" : "text-go"}`}>
            {money(Math.abs(kept), { round: true })}
          </dd>
        </div>
      </dl>
    </Panel>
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
              <strong className="text-on-slab">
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
        <strong className="text-on-slab">
          {money(total / grid.months.length, { round: true })} a month
        </strong>{" "}
        over {plural(grid.months.length, "month")}.
      </p>
    </Title>
  );
}

const WIDE: Part[] = ["noticed"];

export function Overview() {
  const [period, pick] = usePeriod();
  const [customizing, setCustomizing] = useState(false);
  const everything = period === ALL;
  const { data, error, mutate } = useApi<Schemas["OverviewResponse"]>(
    `/insights/overview${period && !everything ? `?month=${encodeURIComponent(period)}` : ""}`,
  );
  const months = useMonths();
  const me = useApi<Schemas["Me"]>("/me").data;
  const week = useWeek();
  const picture = usePicture();
  const extras = [useUpcoming(), useAccounts(), usePay(), useApi("/profile"), week, picture];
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
  const felt = picture.data?.months.find(({ month }) => month === comparison.month);
  const isLatest = place === grid.months.length - 1;
  const layout = me.overview_layout ?? USUAL_LAYOUT;
  // Over many months, the months next to each other are the story.
  const shown: Part[] = !me.overview_layout && everything ? ["chart", ...layout] : layout;

  const parts: Record<Part, () => ReactNode> = {
    safe: () => <SafeToSpend />,
    balances: () => <MoneyNow />,
    noticed: () => <Tips tips={insights.tips} month={comparison.month} />,
    categories: () =>
      everything ? (
        <AllCategories grid={grid} />
      ) : (
        <Panel
          title="Where it went"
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
            sides={Object.fromEntries((felt?.categories ?? []).map((row) => [row.category, row]))}
            before={
              comparison.is_partial
                ? `${monthShort(previousMonth(comparison.month))} 1 to ${comparison.through_day}`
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
          <Kept history={insights.history.slice(-5)} />
        </Panel>
      ),
    investments: () => <InvestmentsPart />,
    goals: () => <GoalsPart />,
  };

  return (
    <>
      <div className="mb-5 flex items-center justify-between gap-1 sm:gap-3">
        <PeriodBar months={grid.months} value={everything ? ALL : comparison.month} onPick={pick} />
        <Button
          look="quiet"
          className="px-2! no-underline! max-sm:hidden!"
          onClick={() => setCustomizing(true)}
        >
          <Icon name="layout" />
          Customize
        </Button>
      </div>
      <CardPaymentsNote />
      <PayNote />
      <div className="mb-4 grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="on-slab flex animate-rise flex-col justify-between gap-8 rounded-md bg-slab p-5 text-on-slab sm:p-8">
          {everything ? <AllTitle grid={grid} /> : <MonthTitle comparison={comparison} />}
          <MonthStrip grid={grid} value={everything ? ALL : comparison.month} onPick={pick} />
        </div>
        <Totals
          came={everything ? sum(grid.in_cents) : (grid.in_cents[place] ?? 0)}
          went={everything ? sum(grid.out_cents) : comparison.current_cents}
          sides={everything ? undefined : felt}
        />
      </div>
      {!everything && (
        // Without anything to do there is no list, and then no card either.
        <Panel title="Waiting for you" className="mb-4 not-has-[li]:hidden">
          <ul className="-mb-2 grid gap-x-8 md:grid-cols-2 2xl:grid-cols-4">
            {isLatest && <WishLink />}
            {isLatest && Boolean(picture.data?.to_rate_count) && (
              <RateLink count={picture.data!.to_rate_count} />
            )}
            {week.data?.week && isLatest && <WeekLink week={week.data.week} />}
            <RecapLink insights={insights} />
          </ul>
        </Panel>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {shown.map((part) => (
          <div
            key={part}
            className={`min-w-0 empty:hidden *:h-full ${WIDE.includes(part) || (everything && part === "chart") ? "lg:col-span-2" : ""}`}
          >
            {parts[part]()}
          </div>
        ))}
      </div>
      <Button
        look="secondary"
        className="mt-4 w-full sm:hidden!"
        onClick={() => setCustomizing(true)}
      >
        <Icon name="layout" />
        Customize this page
      </Button>
      <Disclaimer />
      {customizing && <Customize layout={layout} close={() => setCustomizing(false)} />}
    </>
  );
}
