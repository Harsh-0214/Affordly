"use client";

import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, nearDate, plural, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Explanation } from "./explanation";
import { buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { CategoryIcon, Icon } from "./ui/icon";
import { PageHeader, Panel } from "./ui/page";

type WeekRead = Schemas["WeekRead"];

/** Less than this either way is a usual week. */
const ABOUT_THE_SAME = 1_000;
const DAY_NAMES = new Intl.DateTimeFormat("en-CA", { weekday: "short", timeZone: "UTC" });

export const useWeek = () => useApi<Schemas["WeekResponse"]>("/insights/week");

function dayOfWeek(start: string, place: number): Date {
  return new Date(Date.parse(start) + place * 86_400_000);
}

function comparison({ spent_cents: spent, usual_cents: usual }: WeekRead): string | undefined {
  if (usual === null) return undefined;
  const change = spent - usual;
  if (Math.abs(change) < ABOUT_THE_SAME) return "Right on your usual.";
  return `${money(Math.abs(change), { round: true })} ${change > 0 ? "more" : "less"} than a usual week.`;
}

function Days({ week }: { week: WeekRead }) {
  const top = Math.max(...week.days, 1);
  return (
    <ol
      aria-label="Spent on each day"
      className="grid w-full max-w-2xl grow grid-cols-7 gap-1.5 sm:gap-3"
    >
      {week.days.map((cents, place) => {
        const day = dayOfWeek(week.start, place);
        const spent = Math.max(cents, 0);
        return (
          <li key={place} className="flex flex-col justify-end text-center">
            <span className="figure text-sm font-semibold">
              {spent > 0 ? money(spent, { round: true }) : "$0"}
            </span>
            <span aria-hidden className="mt-1.5 flex h-24 items-end sm:h-32">
              <span
                className={`w-full rounded-sm ${spent > 0 ? "bg-on-slab" : "bg-on-slab/25"}`}
                style={{ height: `max(${(spent / top) * 100}%, 4px)` }}
              />
            </span>
            <span className="mt-1.5 text-sm text-on-slab-soft">{DAY_NAMES.format(day)}</span>
          </li>
        );
      })}
    </ol>
  );
}

function doing(week: WeekRead): { href: string; label: string } | undefined {
  const { kind, category } = week.action;
  switch (kind) {
    case "import":
      return { href: "/import", label: "Import files" };
    case "paid_back":
      return { href: "/spending#owed", label: "Check it off" };
    case "refund":
      return { href: "/spending#refunds", label: "See the refund" };
    case "sort":
      return { href: "/sort", label: "Sort them now" };
    case "limit":
      return { href: "/budget", label: "See your budget" };
    case "trim":
      return {
        href: `/spending?category=${category}&month=${week.end.slice(0, 7)}`,
        label: "See the purchases",
      };
    case "save":
      return { href: "/goals", label: "Go to your goals" };
    case "carry_on":
      return undefined;
  }
}

function OneThing({ week }: { week: WeekRead }) {
  const { label } = useCategories();
  const { action } = week;
  const next = doing(week);
  return (
    <section
      aria-labelledby="one-thing"
      className="flex animate-rise flex-col rounded-md bg-tint p-5 sm:p-7"
    >
      <h2 id="one-thing" className="flex items-center gap-3 text-xl">
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-sm bg-surface text-accent"
        >
          <Icon name={next ? "tip" : "check"} />
        </span>
        {next ? "One thing to do" : "Nothing to do"}
      </h2>
      <Explanation
        explanation={action.explanation}
        categoryName={label}
        round
        className="mt-4 max-w-prose text-lg leading-snug"
      />
      <p className="mt-2 max-w-prose text-lg leading-snug">{action.how}</p>
      {next && (
        <Link href={next.href} className={buttonClass("primary", "mt-6 self-start")}>
          {next.label}
        </Link>
      )}
    </section>
  );
}

function WhereTo({ week }: { week: WeekRead }) {
  const { label } = useCategories();
  const top = Math.max(...week.categories.flatMap((row) => [row.cents, row.usual_cents]), 1);
  return (
    <Panel title="Where it went">
      <ul className="space-y-5">
        {week.categories.map(({ category, cents, usual_cents: usual }) => (
          <li key={category} className="flex items-center gap-4">
            <CategoryIcon category={category} />
            <div className="min-w-0 grow">
              <p className="flex justify-between gap-4 font-semibold">
                <span className="min-w-0 break-words">{label(category)}</span>
                <span className="figure">{money(cents, { round: true })}</span>
              </p>
              <span aria-hidden className="mt-1.5 block h-2.5 overflow-hidden rounded-full bg-well">
                <span
                  className="block h-full rounded-full bg-out"
                  style={{ width: `${(cents / top) * 100}%` }}
                />
              </span>
              {week.usual_cents !== null && (
                <p className="mt-1 text-sm text-ink-soft">
                  {usual > 0
                    ? `Usually ${money(usual, { round: true })} a week`
                    : "Not something you buy every week"}
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

type Fact = { title: string; value: string; about: string };

function AlsoThisWeek({ week }: { week: WeekRead }) {
  const { label } = useCategories();
  const quiet = week.days.filter((cents) => cents <= 0).length;
  const { biggest, sides } = week;
  const facts = [
    biggest && {
      title: "Biggest purchase",
      value: money(biggest.spent_cents, { round: true }),
      about: `${readable(biggest.merchant)}, ${shortDate(biggest.posted_on)}, ${label(biggest.category)}`,
    },
    {
      title: "Days you spent nothing",
      value: String(quiet),
      about: quiet > 0 ? "The best things in life, and so on." : "Busy week! There is always next.",
    },
    (sides.bad_cents > 0 || sides.good_cents > 0) && {
      title: "Regrets",
      value: money(Math.max(sides.bad_cents, 0), { round: true }),
      about:
        sides.bad_cents > 0
          ? "You called it. Knowing is most of the work."
          : `None! And ${money(sides.good_cents, { round: true })} that was worth it.`,
    },
    {
      title: "Bills on top",
      value: money(week.bills_cents, { round: true }),
      about: "Rent, phone and the like. They come when they come, so we keep them apart.",
    },
  ].filter((fact): fact is Fact => Boolean(fact));
  return (
    <Panel title="Also this week">
      <dl className="divide-y divide-line">
        {facts.map(({ title, value, about }) => (
          <div
            key={title}
            className="grid grid-cols-[1fr_auto] gap-x-4 py-3.5 first:pt-0 last:pb-0"
          >
            <dt className="font-semibold">{title}</dt>
            <dd className="figure row-span-2 self-center text-2xl font-bold">{value}</dd>
            <dd className="col-start-1 text-sm text-ink-soft">{about}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

/** The last seven days on one screen, and one thing worth doing about them. */
export function Week() {
  const { data, error, mutate } = useWeek();
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your week" />;
  const { week } = data;
  if (!week) {
    return (
      <>
        <PageHeader title="Your week" />
        <EmptyState
          title="Nothing to check in on yet"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>Add a statement, and your last seven days show up here with one thing to do.</p>
        </EmptyState>
      </>
    );
  }
  const compared = comparison(week);
  return (
    <>
      <PageHeader title="Your week">
        {nearDate(week.start)} to {nearDate(week.end)}, the newest seven days in your statements.
        One minute, one thing to do, done.
      </PageHeader>
      <div className="mb-4 grid gap-4 xl:grid-cols-[2fr_1fr]">
        <div className="on-slab flex animate-rise flex-wrap items-end justify-between gap-x-12 gap-y-8 rounded-md bg-slab p-5 text-on-slab sm:p-8">
          <div>
            <p>
              <span className="block text-lg font-semibold">You spent</span>
              <span className="display mt-2 block pb-[0.09em] text-[clamp(3.25rem,8vw,7rem)]">
                {money(week.spent_cents, { round: true })}
              </span>
            </p>
            <p className="mt-1 text-on-slab-soft">{compared ?? "Without the bills."}</p>
          </div>
          <Days week={week} />
        </div>
        <OneThing week={week} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {week.categories.length > 0 && <WhereTo week={week} />}
        <AlsoThisWeek week={week} />
      </div>
    </>
  );
}

/** The way in from the overview. */
export function WeekLink({ week }: { week: WeekRead }) {
  const quiet = week.days.filter((cents) => cents <= 0).length;
  return (
    <Link
      href="/week"
      className="group flex animate-rise items-center gap-4 rounded-md bg-tint px-5 py-4 transition-colors hover:bg-tint-deep sm:px-7"
    >
      <Icon name="clock" className="size-6 shrink-0 text-accent" />
      <span className="min-w-0 grow">
        <strong>Your week: {money(week.spent_cents, { round: true })}.</strong>{" "}
        {comparison(week) ??
          (quiet > 0 ? `${plural(quiet, "day")} without spending.` : "Have a look.")}{" "}
        {week.action.kind === "carry_on" ? "Nothing to fix." : "One thing to do."}
      </span>
      <Icon
        name="arrow"
        className="shrink-0 transition-transform duration-150 group-hover:translate-x-0.5"
      />
    </Link>
  );
}
