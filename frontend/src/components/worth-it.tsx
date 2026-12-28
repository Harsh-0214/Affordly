"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, monthName, plural, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { RHYTHMS } from "@/lib/rhythms";
import { Explanation } from "./explanation";
import { RateShops } from "./rate-shops";
import { centsOn, SidesBar, SidesLegend, useOpinion, usePicture } from "./sides";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading } from "./ui/feedback";
import { Icon } from "./ui/icon";
import { Disclaimer, PageHeader, Panel } from "./ui/page";
import { ProgressBar } from "./ui/progress";

type Review = Schemas["ReviewRead"];
type Leak = Schemas["LeakRead"];
type Picture = Schemas["PictureRead"];

const ADVICE: Record<Schemas["LeakKind"], { why: string; tip: string }> = {
  fees: {
    why: "You get nothing for this.",
    tip: "Ask your bank to waive it or move to a no-fee account. Pay cards in full to stop interest.",
  },
  borrowing: {
    why: "One of the most expensive ways to borrow.",
    tip: "Ask your bank or a credit union about a small loan or line of credit before the next one.",
  },
  gambling: {
    why: "On average you lose money every time.",
    tip: "If you enjoy it, set a small monthly limit and count it as fun, not a way to earn.",
  },
  delivery: {
    why: "Menu prices are often higher, with a fee and a tip on top.",
    tip: "Order from the restaurant and pick it up, or keep an easy meal in the freezer.",
  },
  price_rise: {
    why: "The price went up.",
    tip: "Ask for the old price, choose a cheaper plan, or cancel. Companies often offer a deal.",
  },
  subscription: {
    why: "It renews whether you use it or not.",
    tip: "Did you use it this month? If not, cancel now. You can always sign up again.",
  },
  convenience: {
    why: "The same things usually cost less at a grocery store.",
    tip: "Add snacks and drinks to your weekly shop.",
  },
  small_habit: {
    why: "Small each time, big together.",
    tip: "Keep the ones you look forward to and skip the ones you barely notice.",
  },
  often: {
    why: "You buy here a lot.",
    tip: "Leave things in the cart for a day. If you forget about them, you did not need them.",
  },
};

function LeakRow({ leak }: { leak: Leak }) {
  const { save, busy, error } = useOpinion(leak.merchant);
  const name = readable(leak.merchant);
  const { why, tip } = ADVICE[leak.kind];
  return (
    <li className="py-5 first:pt-0 last:pb-0">
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="min-w-0 text-lg break-words">{name}</h3>
        <p className="figure shrink-0 text-lg font-bold">
          {money(leak.monthly_cents, { round: true })}
          <span className="text-sm font-normal text-ink-soft"> a month</span>
        </p>
      </div>
      <p className="text-sm text-ink-soft">
        {leak.rhythm ? (
          <>
            {money(leak.each_cents)} {RHYTHMS[leak.rhythm]}.
          </>
        ) : (
          <>
            About {plural(leak.times_a_month, "time")} a month,{" "}
            {money(leak.each_cents, { round: true })} each.
          </>
        )}{" "}
        That is {money(leak.monthly_cents * 12, { round: true })} a year.
      </p>
      <p className="mt-2 max-w-prose">
        <strong>{why}</strong> {tip}
      </p>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
        <Button
          look="secondary"
          busy={busy}
          aria-label={`Cut back on ${name}`}
          onClick={() => save("cut")}
        >
          Cut back
        </Button>
        <Button
          look="quiet"
          className="px-0!"
          disabled={busy}
          aria-label={`${name} is worth it to me`}
          onClick={() => save("keep")}
        >
          Worth it to me
        </Button>
      </div>
    </li>
  );
}

function Leaks({ title, leaks, cents }: { title: string; leaks: Leak[]; cents: number }) {
  if (leaks.length === 0) return null;
  return (
    <Panel
      title={title}
      aside={<p className="figure font-bold">{money(cents, { round: true })} a month</p>}
    >
      <ul className="divide-y divide-line">
        {leaks.map((leak) => (
          <LeakRow key={leak.merchant} leak={leak} />
        ))}
      </ul>
    </Panel>
  );
}

/** One shop the person has decided about, with a way to change their mind. */
function Decided({ merchant, children }: { merchant: string; children: ReactNode }) {
  const { save, busy, error } = useOpinion(merchant);
  const name = readable(merchant);
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base break-words">{name}</h3>
          {children}
        </div>
        <Button
          look="quiet"
          className="shrink-0 px-0! font-normal!"
          busy={busy}
          aria-label={`Undo for ${name}`}
          onClick={() => save(null)}
        >
          Undo
        </Button>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

function progressText(item: Schemas["CuttingRead"]): ReactNode {
  if (item.saved_cents === null) {
    return "Import statements that cover a week or more after this to see how you are doing.";
  }
  const size = money(Math.abs(item.saved_cents), { round: true });
  return (
    <>
      Since then {money(item.since_cents, { round: true })} in {plural(item.days, "day")}:{" "}
      <strong className={item.saved_cents >= 0 ? "text-go" : "text-stop"}>
        {size} {item.saved_cents >= 0 ? "saved" : "more than before"}
      </strong>
    </>
  );
}

function Cutting({ items }: { items: Schemas["CuttingRead"][] }) {
  if (items.length === 0) return null;
  return (
    <Panel title="You are cutting back">
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <Decided key={item.merchant} merchant={item.merchant}>
            <p className="text-sm text-ink-soft">
              {money(item.before_cents, { round: true })} a month until {shortDate(item.decided_on)}
              . {progressText(item)}
            </p>
          </Decided>
        ))}
      </ul>
    </Panel>
  );
}

function WellSpent({ review }: { review: Review }) {
  const { label } = useCategories();
  return (
    <Panel title="Money well spent">
      <p className="mb-3 text-ink-soft">Things you need. Don’t feel bad about these.</p>
      <ul className="divide-y divide-line">
        {review.needs.map((need) => (
          <li key={need.category} className="flex justify-between gap-4 py-2.5">
            <span className="min-w-0 break-words">{label(need.category)}</span>
            <span className="figure font-bold">{money(need.monthly_cents, { round: true })}</span>
          </li>
        ))}
      </ul>
      {review.kept.length > 0 && (
        <>
          <h3 className="mt-5 text-base">Worth it to you</h3>
          <ul className="divide-y divide-line">
            {review.kept.map((shop) => (
              <Decided key={shop.merchant} merchant={shop.merchant}>
                <p className="text-sm text-ink-soft">
                  {money(shop.monthly_cents, { round: true })} a month
                </p>
              </Decided>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}

function Split({ review }: { review: Review }) {
  const { income_cents: income, needs_cents: needs, wants_cents: wants } = review;
  if (!income) {
    return (
      <Panel title="Needs, wants and savings">
        <p>
          You usually spend {money(needs, { round: true })} a month on needs and{" "}
          {money(wants, { round: true })} on wants.{" "}
          <Link href="/budget" className="font-semibold underline underline-offset-4">
            Add your pay
          </Link>{" "}
          to see how that compares with what you earn.
        </p>
      </Panel>
    );
  }
  const rows = [
    { name: "Needs", cents: needs, guide: "50% or less" },
    { name: "Wants", cents: wants, guide: "30% or less" },
    { name: "Left to save", cents: income - needs - wants, guide: "20% or more" },
  ];
  return (
    <Panel title="Needs, wants and savings">
      <ul className="space-y-4">
        {rows.map(({ name, cents, guide }) => {
          const percent = Math.round((cents / income) * 100);
          return (
            <li key={name}>
              <div className="mb-1.5 flex items-baseline justify-between gap-4">
                <h3 className="text-base">{name}</h3>
                <p>
                  <span className="figure font-bold">{percent}%</span>
                  <span className="figure text-sm text-ink-soft">
                    {" "}
                    of pay, {money(cents, { round: true })}
                  </span>
                </p>
              </div>
              <ProgressBar percent={Math.min(Math.max(percent, 0), 100)} />
              <p className="mt-1 text-sm text-ink-soft">Common guide: {guide}</p>
            </li>
          );
        })}
      </ul>
      <p className="mt-4 text-sm text-ink-soft">
        The guide is only a starting point. High rent can push needs well past half.
      </p>
    </Panel>
  );
}

const MONTHS_SHOWN = 6;

/** Every month as one bar, so it shows whether the red part is shrinking. */
function GoodAndBad({ picture }: { picture: Picture }) {
  const months = picture.months.slice(-MONTHS_SHOWN).toReversed();
  const [latest] = months;
  if (!latest) return null;
  const total = (month: typeof latest) =>
    (["need", "good", "bad", "open"] as const).reduce((sum, side) => sum + centsOn(month, side), 0);
  const top = Math.max(...months.map(total));
  return (
    <Panel title="Good and bad, month by month">
      <SidesLegend sides={latest} className="mb-5" />
      <ul className="space-y-3">
        {months.map((month) => {
          const bad = centsOn(month, "bad");
          return (
            <li key={month.month} className="grid grid-cols-[6.5rem_1fr] items-center gap-x-4">
              <Link
                href={`/spending?month=${month.month}${bad > 0 ? "&side=bad" : ""}`}
                className="py-1.5 font-semibold underline-offset-4 hover:underline"
              >
                {monthName(month.month)}
              </Link>
              <SidesBar sides={month} top={top} className="h-6" />
              <p className="col-start-2 text-sm">
                {bad > 0 ? (
                  <span className="font-semibold text-stop">
                    {money(bad, { round: true })} you regret
                  </span>
                ) : (
                  <span className="text-ink-soft">
                    {month.good_cents > 0 ? "No regrets" : "Not rated"}
                  </span>
                )}
              </p>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}

function RegretRow({ regret }: { regret: Schemas["RegretRead"] }) {
  const { save, busy, error } = useOpinion(regret.merchant);
  const name = readable(regret.merchant);
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h4 className="text-base break-words">{name}</h4>
          <p className="text-sm text-ink-soft">
            <span className="figure font-semibold text-stop">
              {money(regret.cents, { round: true })}
            </span>{" "}
            over {plural(regret.times, "purchase")}
          </p>
        </div>
        {regret.is_cutting ? (
          <p className="shrink-0 rounded-full bg-go-pale px-3.5 py-1 text-sm font-semibold text-go">
            Cutting back
          </p>
        ) : (
          <Button
            look="secondary"
            className="shrink-0 px-4!"
            busy={busy}
            aria-label={`Cut back on ${name}`}
            onClick={() => save("cut")}
          >
            Cut back
          </Button>
        )}
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

/** What the regrets have in common, and what could help. */
function WhereItGoesWrong({ picture }: { picture: Picture }) {
  const { label } = useCategories();
  const { patterns, regrets, days_clear } = picture;
  if (regrets.length === 0) return null;
  return (
    <Panel
      title="Where it goes wrong"
      aside={
        days_clear !== null &&
        days_clear > 6 && (
          <p className="font-semibold text-go">{plural(days_clear, "day")} without a regret</p>
        )
      }
    >
      {patterns.length > 0 ? (
        <ul className="space-y-5">
          {patterns.map(({ kind, explanation, how }) => (
            <li key={kind} className="flex gap-4">
              <span
                aria-hidden
                className={`flex size-10 shrink-0 items-center justify-center rounded-sm ${
                  kind === "less" ? "bg-go-pale text-go" : "bg-stop-pale text-stop"
                }`}
              >
                <Icon name={PATTERN_ICONS[kind]} />
              </span>
              <div>
                <Explanation
                  explanation={explanation}
                  categoryName={label}
                  round
                  className="max-w-prose text-lg leading-snug font-medium"
                />
                <p className="mt-1 max-w-prose text-ink-soft">{how}</p>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-ink-soft">
          No pattern yet. Rate a few more and we&apos;ll tell you what they have in common.
        </p>
      )}
      <h3 className="mt-6 text-base">Biggest regrets, last three months</h3>
      <ul className="divide-y divide-line">
        {regrets.map((regret) => (
          <RegretRow key={regret.merchant} regret={regret} />
        ))}
      </ul>
    </Panel>
  );
}

const PATTERN_ICONS = {
  big_one: "card",
  shop: "shop",
  category: "scale",
  after_pay: "accounts",
  weekend: "calendar",
  small: "repeat",
  less: "good",
  more: "alert",
} as const satisfies Record<Schemas["PatternKind"], string>;

function title(picture: Picture, wasted: number): string {
  if (picture.monthly_bad_cents > 0)
    return `You regret about ${money(picture.monthly_bad_cents, { round: true })} a month`;
  if (wasted > 0) return `About ${money(wasted, { round: true })} a month looks wasted`;
  return "Nothing here looks like a waste";
}

export function WorthIt() {
  const { data, error, mutate } = useApi<Schemas["ReviewResponse"]>("/worth-it");
  const picture = usePicture();
  const failed = error ?? picture.error;
  if (failed) return <LoadFailed error={failed} retry={() => (mutate(), picture.mutate())} />;
  if (!data || !picture.data) return <Loading what="your spending check" />;
  const { review } = data;
  if (!review) {
    return (
      <>
        <PageHeader title="Worth it or waste?" />
        <EmptyState
          title="We check this against what you really buy"
          action={
            <Link href="/import" className={buttonClass()}>
              Import statements
            </Link>
          }
        >
          <p>Import your statements and we will point out what is easy to cut.</p>
        </EmptyState>
      </>
    );
  }
  const { waste_cents: wasted } = review;
  const regretted = picture.data.monthly_bad_cents;
  const boost = regretted > 0 ? picture.data.boost : review.boost;
  const yearly = (regretted || wasted) * 12;
  return (
    <>
      <PageHeader title={title(picture.data, wasted)}>
        <p>
          {yearly > 0 && `That is ${money(yearly, { round: true })} a year. `}
          {boost && (
            <>
              Put toward {boost.name}, it would get you there {plural(boost.months_sooner, "month")}{" "}
              sooner.{" "}
            </>
          )}
          Spending on what you love is fine. You tell us which is which, and we find where it goes
          wrong.
        </p>
      </PageHeader>
      <div className="grid items-start gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="min-w-0 space-y-6">
          <RateShops shops={picture.data.to_rate} count={picture.data.to_rate_count} />
          <WhereItGoesWrong picture={picture.data} />
          <Cutting items={review.cutting} />
          <Leaks title="Probably a waste" leaks={review.waste} cents={wasted} />
          <Leaks title="Worth a second look" leaks={review.maybe} cents={review.maybe_cents} />
        </div>
        <div className="min-w-0 space-y-6">
          <GoodAndBad picture={picture.data} />
          <Split review={review} />
          <WellSpent review={review} />
          <Link
            href="/subscriptions"
            className="group flex animate-rise items-center gap-4 rounded-md bg-tint px-5 py-4 transition-colors hover:bg-tint-deep sm:px-7"
          >
            <Icon name="repeat" className="size-6 shrink-0 text-accent" />
            <span className="min-w-0 grow">
              <strong>Subscriptions.</strong> Everything you pay on repeat, by the year.
            </span>
            <Icon name="arrow" />
          </Link>
        </div>
      </div>
      <Disclaimer />
    </>
  );
}
