"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { Schemas } from "@/lib/api";
import { money, monthName, monthShort } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { ALL } from "@/lib/period";
import { KeptSlab, RecapCard } from "./recap";
import { buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Icon } from "./ui/icon";
import { PageHeader, Panel } from "./ui/page";

type Year = Schemas["YearRead"];

const LOOKS: Record<Year["lines"][number]["kind"], Parameters<typeof RecapCard>[0]["look"]> = {
  best_month: { title: "Your best month", icon: "star", tone: "bg-go-pale text-go" },
  biggest_slice: { title: "Biggest slice", icon: "accounts", tone: "bg-tint text-accent" },
  win: { title: "Biggest win", icon: "goals", tone: "bg-go-pale text-go" },
  crept_up: { title: "What crept up", icon: "invest", tone: "bg-wait-pale text-wait" },
  regular: { title: "Your regular", icon: "shop", tone: "bg-tint text-accent" },
  quiet_days: { title: "Quiet days", icon: "moon", tone: "bg-tint text-accent" },
};

/** What was left of each month, with the biggest one as wide as there is room. */
function EachMonth({ months }: { months: Year["months"] }) {
  const most = Math.max(1, ...months.map(({ kept_cents: kept }) => Math.abs(kept)));
  return (
    <ol>
      {months.map(({ month, kept_cents: kept }) => (
        <li key={month}>
          <Link
            href={`/recap?month=${month}`}
            className="flex min-h-11 items-center gap-3 rounded-sm transition-colors hover:bg-canvas"
          >
            <span className="w-10 shrink-0 font-semibold">
              <span aria-hidden>{monthShort(month)}</span>
              <span className="sr-only">{monthName(month)}</span>
            </span>
            <span aria-hidden className="h-5 min-w-0 grow">
              <span
                className={`block h-full min-w-1 animate-grow rounded-[6px] ${kept < 0 ? "bg-stop" : "bg-chart"}`}
                style={{ width: `${(Math.abs(kept) / most) * 100}%` }}
              />
            </span>
            <span
              className={`figure w-28 shrink-0 text-right font-bold ${kept < 0 ? "text-stop" : ""}`}
            >
              {money(Math.abs(kept), { round: true })}
              <span className="font-normal"> {kept < 0 ? "short" : "kept"}</span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function OtherYears({ years, year }: { years: number[]; year: number }) {
  const place = years.indexOf(year);
  const before = years[place - 1];
  const after = years[place + 1];
  return (
    <nav aria-label="Other recaps" className="mb-7 flex flex-wrap gap-3">
      {before && (
        <Link href={`/recap/year?year=${before}`} className={buttonClass("secondary")}>
          <Icon name="left" />
          {before}
        </Link>
      )}
      {after && (
        <Link href={`/recap/year?year=${after}`} className={buttonClass("secondary")}>
          {after}
          <Icon name="right" />
        </Link>
      )}
      <Link href="/recap" className={buttonClass("secondary")}>
        <Icon name="months" />
        Monthly recap
      </Link>
    </nav>
  );
}

/** A year in a few cards: a look back that takes a minute, and is nice to take. */
export function YearRecap() {
  const year = useSearchParams().get("year");
  const { data, error, mutate } = useApi<Schemas["YearResponse"]>(
    `/insights/year${year ? `?year=${encodeURIComponent(year)}` : ""}`,
  );
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your year" />;
  const { recap } = data;
  if (!recap) {
    return (
      <>
        <PageHeader title="How your year went" />
        <EmptyState
          title="Not enough months yet"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>
            Three finished months in a year are enough for a recap. Older statements count too, so
            drop in whatever your bank lets you download.
          </p>
        </EmptyState>
      </>
    );
  }
  const count = recap.months.length;
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title={recap.is_whole ? `Your ${recap.year}` : `Your ${recap.year} so far`}>
          {recap.is_whole
            ? "Twelve months, all wrapped up. You did a whole year of this!"
            : `The ${count} finished months we have statements for.`}
        </PageHeader>
        <OtherYears years={recap.years} year={recap.year} />
      </div>
      <KeptSlab
        {...recap}
        cheer="Every dollar of that is still on your team."
        comfort="Now you know where you stand, and that is how it turns around."
      />
      <div className="grid gap-4 lg:grid-cols-2">
        {recap.in_cents > 0 && (
          <Panel title="Month by month">
            <EachMonth months={recap.months} />
          </Panel>
        )}
        <ul
          className={`stagger grid gap-4 ${recap.in_cents > 0 ? "xl:grid-cols-2" : "md:grid-cols-2 lg:col-span-2 xl:grid-cols-3"}`}
        >
          {recap.lines.map((line) => (
            <RecapCard
              key={line.kind}
              look={LOOKS[line.kind]}
              explanation={line.explanation}
              month={ALL}
            />
          ))}
        </ul>
      </div>
    </>
  );
}
