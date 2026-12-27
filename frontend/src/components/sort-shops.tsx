"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { CardPaymentsNote } from "./card-payments-note";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { SortWithAi } from "./sort-with-ai";
import { buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading, SuccessNote } from "./ui/feedback";
import { PageHeader } from "./ui/page";

type Shop = Schemas["UnsortedShopRead"];

/** The usual answers, one press each. Everything else is in the list beside them. */
const QUICK = ["groceries", "dining", "shopping", "transport", "entertainment", "transfers"];

function ShopRow({
  shop,
  busy,
  onPick,
  onAdd,
}: {
  shop: Shop;
  busy: boolean;
  onPick: (category: string) => void;
  onAdd: () => void;
}) {
  const { own, label } = useCategories();
  const name = readable(shop.description);
  return (
    <li className="py-4">
      <div className="mb-3 flex items-baseline justify-between gap-4">
        <h2 className="min-w-0 text-base break-words">
          {name}
          <span className="block text-sm font-normal text-ink-soft">
            {plural(shop.count, "time")}, last on {shortDate(shop.last_on)}
          </span>
        </h2>
        <span className="figure shrink-0 font-bold">{money(shop.out_cents)}</span>
      </div>
      <div role="group" aria-label={`Category for ${name}`} className="flex flex-wrap gap-2">
        {QUICK.map((key) => (
          <button
            key={key}
            type="button"
            disabled={busy}
            onClick={() => onPick(key)}
            className="min-h-11 rounded-sm border border-line-strong bg-surface px-3.5 text-sm font-semibold transition-colors hover:border-accent hover:bg-tint disabled:opacity-60"
          >
            {label(key)}
          </button>
        ))}
        <select
          aria-label={`Another category for ${name}`}
          value=""
          disabled={busy}
          onChange={({ target }) =>
            target.value === ADD_CATEGORY ? onAdd() : onPick(target.value)
          }
          className="chevron min-h-11 rounded-sm border border-line-strong bg-surface px-3.5 text-sm"
        >
          <option value="">Something else</option>
          <option value={ADD_CATEGORY}>+ Add your own category</option>
          <CategoryOptions own={own} />
        </select>
      </div>
    </li>
  );
}

/** The few shops we did not recognise. One answer sorts every purchase there, now and later. */
export function SortShops() {
  const { data, error, mutate } = useApi<Schemas["UnsortedList"]>("/transactions/unsorted");
  const { label } = useCategories();
  const { run, busy, error: problem } = useAction();
  const [adding, setAdding] = useState<Shop>();
  const [notice, setNotice] = useState<string>();
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="shops to sort" />;

  const pick = (shop: Shop, category: string, name = label(category)) =>
    run(async () => {
      await api(`/transactions/${shop.transaction_id}/category`, "PATCH", { category });
      setNotice(`${readable(shop.description)} now counts as ${name}. We will remember it.`);
    });

  return (
    <div>
      <PageHeader title="Sort the rest">
        We sort purchases on our own. These are the shops we did not know. Answer once for each and
        we remember it for every purchase there.
      </PageHeader>
      <CardPaymentsNote />
      <div className="mb-4 space-y-3 empty:hidden">
        {notice && <SuccessNote>{notice}</SuccessNote>}
        {problem && <ErrorNote>{problem}</ErrorNote>}
      </div>
      {data.shops.length === 0 ? (
        <EmptyState
          title="All sorted"
          action={
            <Link href="/overview" className={buttonClass()}>
              See my overview
            </Link>
          }
        >
          <p>Every purchase has a category.</p>
        </EmptyState>
      ) : (
        <>
          <SortWithAi onDone={setNotice} />
          <p className="mb-2 text-sm text-ink-soft">{plural(data.shops.length, "shop")} left</p>
          <ul className="divide-y divide-line rounded-md bg-surface px-4 sm:px-6">
            {data.shops.map((shop) => (
              <ShopRow
                key={shop.transaction_id}
                shop={shop}
                busy={busy}
                onPick={(category) => pick(shop, category)}
                onAdd={() => setAdding(shop)}
              />
            ))}
          </ul>
        </>
      )}
      {adding && (
        <CategoryDialog
          forWhat={readable(adding.description)}
          close={() => setAdding(undefined)}
          onSaved={async ({ key, name }) => {
            await pick(adding, key, name);
            setAdding(undefined);
          }}
        />
      )}
    </div>
  );
}
