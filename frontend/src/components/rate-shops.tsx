"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { OPINIONS, rate, Thumbs, type Verdict } from "./sides";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { CategoryIcon, Icon } from "./ui/icon";
import { Panel } from "./ui/page";

type Shop = Schemas["ToRateRead"];
type Answer = { name: string; undo: () => Promise<unknown> };

/** One answer covers the shop. A single visit is only about that visit. */
async function answer(shop: Shop, verdict: Verdict): Promise<Answer["undo"]> {
  const [only] = shop.purchases;
  if (shop.purchases.length === 1) {
    await rate({ ids: [only!.id] }, verdict);
    return () => rate({ ids: [only!.id] }, null);
  }
  const say = (opinion: Schemas["Opinion"] | null) =>
    api("/worth-it/opinions", "PUT", { merchant: shop.merchant, opinion });
  await say(OPINIONS[verdict]);
  return () => say(null);
}

function Purchases({ shop }: { shop: Shop }) {
  const { run, busy, error } = useAction();
  return (
    <>
      <ul className="mt-4 divide-y divide-line border-t border-line">
        {shop.purchases.map(({ id, posted_on, amount_cents }) => (
          <li key={id} className="flex items-center gap-4 py-1.5">
            <span className="grow">{shortDate(posted_on)}</span>
            <span className="figure font-bold">{money(-amount_cents)}</span>
            <Thumbs
              about={`${money(-amount_cents)} on ${shortDate(posted_on)}`}
              busy={busy}
              onRate={(verdict) => run(() => rate({ ids: [id] }, verdict))}
            />
          </li>
        ))}
      </ul>
      {error && <ErrorNote>{error}</ErrorNote>}
    </>
  );
}

/** One shop at a time, one tap each. */
export function RateShops({ shops, count }: { shops: Shop[]; count: number }) {
  const { label } = useCategories();
  const { run, busy, error } = useAction();
  const [skipped, setSkipped] = useState<string[]>([]);
  const [open, setOpen] = useState<string>();
  const [last, setLast] = useState<Answer>();
  const left = shops.filter(({ merchant }) => !skipped.includes(merchant));
  const shop = left[0];
  const name = shop && readable(shop.merchant);

  const say = (verdict: Verdict) =>
    run(async () => setLast({ name: name!, undo: await answer(shop!, verdict) }));

  const undo = last && (
    <p role="status" className="mt-4 text-sm text-ink-soft">
      {last.name}: saved.{" "}
      <button
        type="button"
        disabled={busy}
        onClick={() => run(async () => (await last.undo(), setLast(undefined)))}
        className="min-h-11 font-semibold text-ink underline underline-offset-4"
      >
        Undo
      </button>
    </p>
  );

  if (!shop) {
    return (
      <Panel title="All rated">
        <p>
          {count > 0
            ? "You skipped the rest. They'll be here if you change your mind."
            : "That's everything from the last two months. The more you rate, the better we get at spotting what goes wrong."}
        </p>
        {undo}
      </Panel>
    );
  }
  return (
    <Panel
      title="Good buy or regret?"
      aside={
        <p className="text-sm text-ink-soft">
          {count - skipped.length === 1 ? "Last one" : `${count - skipped.length} to go`}
        </p>
      }
    >
      <div key={shop.merchant} className="animate-pop">
        <div className="flex items-center gap-4">
          <CategoryIcon category={shop.category} />
          <div className="min-w-0 grow">
            <h3 className="text-2xl break-words">{name}</h3>
            <p className="text-sm text-ink-soft">
              {label(shop.category)},{" "}
              {shop.purchases.length === 1
                ? shortDate(shop.purchases[0]!.posted_on)
                : `${plural(shop.purchases.length, "time")} in two months`}
            </p>
          </div>
          <p className="figure shrink-0 text-2xl font-bold">{money(shop.cents, { round: true })}</p>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => say("good")}
            className="flex min-h-16 items-center justify-center gap-3 rounded-md bg-go-pale text-lg font-bold text-go transition-[transform,filter] duration-150 ease-glide hover:brightness-95 active:scale-[0.97] disabled:opacity-60"
          >
            <Icon name="good" />
            Worth it
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => say("bad")}
            className="flex min-h-16 items-center justify-center gap-3 rounded-md bg-stop-pale text-lg font-bold text-stop transition-[transform,filter] duration-150 ease-glide hover:brightness-95 active:scale-[0.97] disabled:opacity-60"
          >
            <Icon name="bad" />
            Regret
          </button>
        </div>
        <div className="mt-2 flex flex-wrap justify-between gap-x-4">
          {shop.purchases.length > 1 && (
            <Button
              look="quiet"
              className="px-0!"
              aria-expanded={open === shop.merchant}
              onClick={() => setOpen(open ? undefined : shop.merchant)}
            >
              It depends
            </Button>
          )}
          <Button
            look="quiet"
            className="ml-auto px-0!"
            onClick={() => setSkipped([...skipped, shop.merchant])}
          >
            Skip
          </Button>
        </div>
        {open === shop.merchant && <Purchases shop={shop} />}
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      {undo}
    </Panel>
  );
}

/** The way in from the overview. */
export function RateLink({ count }: { count: number }) {
  return (
    <Link
      href="/worth-it"
      className="group flex animate-rise items-center gap-4 rounded-md bg-tint px-5 py-4 transition-colors hover:bg-tint-deep sm:px-7"
    >
      <Icon name="good" className="size-6 shrink-0 text-accent" />
      <span className="min-w-0 grow">
        <strong>Good buy or regret?</strong> {plural(count, "shop")} to rate, one tap each.
      </span>
      <Icon
        name="arrow"
        className="shrink-0 transition-transform duration-150 group-hover:translate-x-0.5"
      />
    </Link>
  );
}
