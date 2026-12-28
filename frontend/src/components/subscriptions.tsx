"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { Schemas } from "@/lib/api";
import { money, nearDate, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { RHYTHMS } from "@/lib/rhythms";
import { OPINIONS, Thumbs, useOpinion } from "./sides";
import { buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading } from "./ui/feedback";
import { CategoryIcon } from "./ui/icon";
import { Disclaimer, PageHeader, Panel } from "./ui/page";

type Subscription = Schemas["SubscriptionRead"];

function Row({ item }: { item: Subscription }) {
  const { save, busy, error } = useOpinion(item.merchant);
  const name = readable(item.merchant);
  const side = item.opinion === "keep" ? "good" : item.opinion === "cut" ? "bad" : undefined;
  return (
    <li className="py-4 first:pt-0 last:pb-0">
      <div className="flex items-start gap-4">
        <span className="hidden sm:block">
          <CategoryIcon category={item.category} />
        </span>
        <div className="min-w-0 grow">
          <div className="flex items-baseline justify-between gap-4">
            <h3 className="min-w-0 text-lg break-words">{name}</h3>
            <p className="figure shrink-0 text-lg font-bold">
              {money(item.yearly_cents, { round: true })}
              <span className="text-sm font-normal text-ink-soft"> a year</span>
            </p>
          </div>
          <div className="flex items-end justify-between gap-4">
            <div className="text-sm text-ink-soft">
              <p>
                {money(item.latest_cents)} {RHYTHMS[item.rhythm]}, next around{" "}
                {shortDate(item.next_expected)}
              </p>
              <p>
                {money(item.paid_cents, { round: true })} paid since {nearDate(item.since)}
              </p>
            </div>
            <Thumbs
              side={side}
              about={name}
              busy={busy}
              onRate={(verdict) => save(verdict && OPINIONS[verdict])}
            />
          </div>
          {item.rose_on && (
            <p className="mt-2 inline-block rounded-sm bg-wait-pale px-3 py-1 text-sm text-wait">
              Went up {money(item.increase_cents)} on {shortDate(item.rose_on)}. That is{" "}
              {money(item.rise_yearly_cents, { round: true })} more a year.
            </p>
          )}
          {side === "bad" && (
            <p className="mt-2 max-w-prose">
              Cancel it and {money(item.yearly_cents, { round: true })} a year is yours again. Five
              minutes, best paid job you will have this week.
            </p>
          )}
          {error && <ErrorNote>{error}</ErrorNote>}
        </div>
      </div>
    </li>
  );
}

function Group({
  title,
  about,
  items,
}: {
  title: string;
  about: ReactNode;
  items: Subscription[];
}) {
  if (items.length === 0) return null;
  const yearly = items.reduce((sum, item) => sum + item.yearly_cents, 0);
  return (
    <Panel
      title={title}
      aside={<p className="figure font-bold">{money(yearly, { round: true })} a year</p>}
    >
      <p className="-mt-2 mb-5 max-w-prose text-ink-soft">{about}</p>
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <Row key={item.merchant} item={item} />
        ))}
      </ul>
    </Panel>
  );
}

function Stopped({ items }: { items: Subscription[] }) {
  if (items.length === 0) return null;
  return (
    <Panel title="Looks stopped">
      <p className="-mt-2 mb-4 max-w-prose text-ink-soft">
        No charge when we expected one. If you cancelled, well done!
      </p>
      <ul className="divide-y divide-line">
        {items.map(({ merchant, last_charged, yearly_cents }) => (
          <li key={merchant} className="flex items-baseline justify-between gap-4 py-3">
            <span className="min-w-0 break-words">
              {readable(merchant)}
              <span className="block text-sm text-ink-soft">
                Last paid {nearDate(last_charged)}
              </span>
            </span>
            <span className="figure shrink-0 font-bold text-go">
              {money(yearly_cents, { round: true })} a year saved
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/** Everything that is paid again and again, by what it costs in a year. */
export function Subscriptions() {
  const { data, error, mutate } = useApi<Schemas["SubscriptionList"]>("/subscriptions");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your subscriptions" />;
  const active = data.items.filter((item) => item.is_active);
  if (data.items.length === 0) {
    return (
      <>
        <PageHeader title="Subscriptions" />
        <EmptyState
          title="Nothing repeats yet"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>With about three months of statements we can spot everything you pay on repeat.</p>
        </EmptyState>
      </>
    );
  }
  return (
    <>
      <PageHeader title={`${money(data.yearly_cents, { round: true })} a year on repeat`}>
        <p>
          That is {money(data.monthly_cents, { round: true })} a month that leaves by itself. Give
          each one a thumb: is it still worth it?
        </p>
      </PageHeader>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Group
          title="You picked these"
          about="Did you use it this month? If not, you can always sign up again later."
          items={active.filter((item) => !item.is_need)}
        />
        <div className="space-y-6">
          <Group
            title="Bills you need"
            about="You can't skip these, but a five minute call can make them cheaper."
            items={active.filter((item) => item.is_need)}
          />
          <Stopped items={data.items.filter((item) => !item.is_active)} />
        </div>
      </div>
      <Disclaimer />
    </>
  );
}
