"use client";

import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, monthAndYear, monthName } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { previousMonth, usePeriod } from "@/lib/period";
import { Explanation } from "./explanation";
import { buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Icon, type IconName } from "./ui/icon";
import { PageHeader } from "./ui/page";

type Look = { title: string; icon: IconName; tone: string };

const LOOKS: Record<Schemas["RecapLineRead"]["kind"], Look> = {
  win: { title: "Biggest win", icon: "goals", tone: "bg-go-pale text-go" },
  crept_up: { title: "What crept up", icon: "invest", tone: "bg-wait-pale text-wait" },
  regular: { title: "Your regular", icon: "shop", tone: "bg-tint text-accent" },
  quiet_days: { title: "Quiet days", icon: "moon", tone: "bg-tint text-accent" },
};

/** One thing worth telling about a month or a year, with a way to see what is behind it. */
export function RecapCard({
  look: { title, icon, tone },
  explanation,
  month,
}: {
  look: Look;
  explanation: Schemas["ExplanationRead"];
  month: string;
}) {
  const { label } = useCategories();
  const about = explanation.facts.find(({ kind }) => ["category", "merchant"].includes(kind));
  const query = new URLSearchParams({ month });
  if (about) query.set(about.kind === "category" ? "category" : "search", String(about.value));
  return (
    <li className="flex animate-rise flex-col rounded-md bg-surface p-5 sm:p-7">
      <h2 className="flex items-center gap-3 text-xl">
        <span
          aria-hidden
          className={`flex size-10 shrink-0 items-center justify-center rounded-sm ${tone}`}
        >
          <Icon name={icon} />
        </span>
        {title}
      </h2>
      <Explanation
        explanation={explanation}
        categoryName={label}
        round
        className="mt-4 max-w-prose text-lg leading-snug"
      />
      {about && (
        <Link
          href={`/spending?${query}`}
          className="mt-auto inline-flex min-h-11 items-end gap-1.5 self-start pt-2 font-semibold text-accent underline-offset-4 hover:underline"
        >
          See the purchases
        </Link>
      )}
    </li>
  );
}

/** The big number at the top, with money in and out beside it. */
export function KeptSlab({
  in_cents: cameIn,
  out_cents: wentOut,
  kept_cents: kept,
  cheer,
  comfort,
}: {
  in_cents: number;
  out_cents: number;
  kept_cents: number;
  cheer: string;
  comfort: string;
}) {
  const short = kept < 0;
  return (
    <div className="on-slab mb-4 flex animate-rise flex-wrap items-end justify-between gap-x-12 gap-y-6 rounded-md bg-slab p-5 text-on-slab sm:p-8">
      <div>
        <p>
          <span className="block text-lg font-semibold">
            {cameIn <= 0 ? "You spent" : short ? "You were short" : "You kept"}
          </span>
          <span className="display mt-2 block pb-[0.09em] text-[clamp(3.25rem,8vw,7rem)]">
            {money(cameIn <= 0 ? wentOut : Math.abs(kept), {
              round: true,
            })}
          </span>
        </p>
        {cameIn > 0 && <p className="mt-1 text-on-slab-soft">{short ? comfort : cheer}</p>}
      </div>
      {cameIn > 0 && (
        <dl className="flex flex-wrap gap-x-10 gap-y-3">
          {[["Money in", cameIn] as const, ["Money out", wentOut] as const].map(
            ([title, cents]) => (
              <div key={title}>
                <dt className="text-on-slab-soft">{title}</dt>
                <dd className="figure text-3xl font-bold">{money(cents, { round: true })}</dd>
              </div>
            ),
          )}
        </dl>
      )}
    </div>
  );
}

function Steps({ months, month }: { months: string[]; month: string }) {
  const place = months.indexOf(month);
  const step = (to: string | undefined, side: "left" | "right") =>
    to && (
      <Link href={`/recap?month=${to}`} className={buttonClass("secondary")}>
        {side === "left" && <Icon name="left" />}
        {monthName(to)}
        {side === "right" && <Icon name="right" />}
      </Link>
    );
  return (
    <nav aria-label="Other months" className="mb-7 flex flex-wrap gap-3">
      {step(months[place - 1], "left")}
      {step(months[place + 1], "right")}
      <Link href={`/recap/year?year=${month.slice(0, 4)}`} className={buttonClass("secondary")}>
        <Icon name="star" />
        Your {month.slice(0, 4)}
      </Link>
    </nav>
  );
}

/** How a finished month went, in a few cards. */
export function Recap() {
  const [month] = usePeriod();
  const { label } = useCategories();
  const { data, error, mutate } = useApi<Schemas["RecapResponse"]>(
    `/insights/recap${month ? `?month=${encodeURIComponent(month)}` : ""}`,
  );
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your month" />;
  const { recap } = data;
  if (!recap) {
    return (
      <>
        <PageHeader title="How your month went" />
        <EmptyState
          title={month ? "No recap for this month" : "Your first recap is on its way"}
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>
            We need a whole month from each of your accounts. Once it is in, you&apos;ll get what
            you kept, your biggest win and one thing to try next.
          </p>
        </EmptyState>
      </>
    );
  }
  const name = monthName(recap.month);
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title={`How ${name} went`}>
          {monthAndYear(recap.month)}, all wrapped up. No homework, just the good bits and one idea.
        </PageHeader>
        <Steps months={recap.months} month={recap.month} />
      </div>
      <KeptSlab
        {...recap}
        cheer="Nice! That is money with a future."
        comfort="It happens. A new month is a clean page."
      />
      <ul className="stagger grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {recap.lines.map((line) => (
          <RecapCard
            key={line.kind}
            look={LOOKS[line.kind]}
            explanation={line.explanation}
            month={recap.month}
          />
        ))}
        <li className="flex animate-rise flex-col rounded-md bg-tint p-5 sm:p-7">
          <h2 className="flex items-center gap-3 text-xl">
            <span
              aria-hidden
              className="flex size-10 shrink-0 items-center justify-center rounded-sm bg-surface text-accent"
            >
              <Icon name="tip" />
            </span>
            One thing to try
          </h2>
          <p className="mt-4 max-w-prose text-lg leading-snug">{recap.try_next}</p>
          {recap.try_category && (
            <Link
              href={`/budget?limit=${recap.try_category}`}
              className="mt-auto inline-flex min-h-11 items-end self-start pt-2 font-semibold text-accent underline-offset-4 hover:underline"
            >
              Set a limit for {label(recap.try_category).toLowerCase()}
            </Link>
          )}
        </li>
      </ul>
    </>
  );
}

const MONTHS_FOR_A_YEAR = 3;

/** The way in from the overview: while a month is new, the one before it is worth a look. */
export function RecapLink({ insights }: { insights: Schemas["Insights"] }) {
  const { month, is_partial } = insights.comparison;
  const about = is_partial ? previousMonth(month) : month;
  const totals = insights.history.find((known) => known.month === about && !known.is_partial);
  if (!totals) return null;
  const kept = totals.in_cents > 0 && totals.kept_cents > 0;
  const [year = "", number] = about.split("-");
  const finished = insights.history.filter(
    (known) => known.month.startsWith(year) && !known.is_partial,
  );
  // Once December is in, the whole year is the better story. Its months are one press away.
  const isYear = number === "12" && finished.length >= MONTHS_FOR_A_YEAR;
  return (
    <Link
      href={isYear ? `/recap/year?year=${year}` : `/recap?month=${about}`}
      className="group mb-4 flex animate-rise items-center gap-4 rounded-md bg-tint px-5 py-4 transition-colors hover:bg-tint-deep sm:px-7"
    >
      <Icon name={isYear ? "star" : "months"} className="size-6 shrink-0 text-accent" />
      <span className="min-w-0 grow">
        <strong>{isYear ? `That is a wrap on ${year}!` : `How ${monthName(about)} went.`}</strong>{" "}
        {isYear
          ? "Your best month, your regular spot and what you kept."
          : kept
            ? `You kept ${money(totals.kept_cents, { round: true })}. See what stood out.`
            : "The good bits, and one thing to try."}
      </span>
      <Icon
        name="arrow"
        className="shrink-0 transition-transform duration-150 group-hover:translate-x-0.5"
      />
    </Link>
  );
}
