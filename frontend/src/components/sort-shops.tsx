"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { CardPaymentsNote } from "./card-payments-note";
import { AssignBar, Floating, type Notice, PickBox, undoAction } from "./assign-bar";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { SortWithAi } from "./sort-with-ai";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { TextField } from "./ui/field";
import { PageHeader } from "./ui/page";

type Shop = Schemas["UnsortedShopRead"];

/** The most one request takes. */
const MAX_PICKED = 1000;

/** The usual answers, one press each. Everything else is in the list beside them. */
const QUICK = ["groceries", "dining", "shopping", "transport", "entertainment", "transfers"];

function ShopRow({
  shop,
  busy,
  picked,
  onTick,
  onPick,
  onAdd,
}: {
  shop: Shop;
  busy: boolean;
  picked: boolean;
  onTick: (picked: boolean) => void;
  onPick: (category: string) => void;
  onAdd: () => void;
}) {
  const { own, label } = useCategories();
  const name = readable(shop.description);
  return (
    <li className={`-mx-4 px-4 py-4 transition-colors sm:-mx-6 sm:px-6 ${picked ? "bg-tint" : ""}`}>
      <div className="mb-3 flex items-start gap-2">
        <PickBox label={`Pick ${name}`} checked={picked} onChange={onTick} />
        <h2 className="min-w-0 grow text-base break-words">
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
  const [notice, setNotice] = useState<Notice>();
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState(new Set<string>());
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="shops to sort" />;

  const pick = (shop: Shop, category: string, name = label(category)) =>
    run(async () => {
      await api(`/transactions/${shop.transaction_id}/category`, "PATCH", {
        category,
        scope: "shop",
      });
      tick([shop.transaction_id], false);
      setNotice({
        text: `${readable(shop.description)} now counts as ${name}. We'll remember it.`,
      });
    });

  const wanted = search.trim().toLowerCase();
  const shown = data.shops.filter(({ description }) => description.toLowerCase().includes(wanted));
  const shownIds = shown.slice(0, MAX_PICKED).map(({ transaction_id }) => transaction_id);

  function tick(ids: string[], on: boolean) {
    setPicked((before) => {
      const after = new Set(before);
      for (const id of ids)
        if (on) after.add(id);
        else after.delete(id);
      return after;
    });
  }

  const assign = (category: string, name: string) =>
    run(async () => {
      const { updated, change_id } = await api<Schemas["BulkUpdated"]>(
        "/transactions/bulk",
        "POST",
        { category, ids: [...picked], remember_shops: true },
      );
      setNotice({
        text: `${plural(picked.size, "shop")} (${plural(updated, "purchase")}) now ${picked.size === 1 ? "counts" : "count"} as ${name}. We'll remember ${picked.size === 1 ? "it" : "them"}.`,
        action: undoAction(change_id),
      });
      setPicked(new Set());
      setSearch("");
    });

  return (
    <div>
      <PageHeader title="Sort the rest">
        We sort purchases on our own. These are the shops we did not know. Answer once for each and
        we remember it for every purchase there. Or tick a bunch and sort them in one go.
      </PageHeader>
      <CardPaymentsNote />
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
          <SortWithAi onDone={(text) => setNotice({ text })} />
          <div className="mb-4 sm:max-w-md">
            <TextField
              label="Search these shops"
              type="search"
              value={search}
              maxLength={80}
              onChange={({ target }) => {
                setSearch(target.value);
                setPicked(new Set());
              }}
            />
          </div>
          <p className="mb-2 text-sm text-ink-soft">
            {wanted
              ? `${shown.length} of ${plural(data.shops.length, "shop")} left`
              : `${plural(data.shops.length, "shop")} left`}
          </p>
          {shown.length === 0 && (
            <p className="rounded-md bg-surface p-6">
              No shop here says that.{" "}
              <Button look="quiet" onClick={() => setSearch("")}>
                Show them all
              </Button>
            </p>
          )}
          <ul className="divide-y divide-line overflow-hidden rounded-md bg-surface px-4 empty:hidden sm:px-6">
            {shown.length > 0 && (
              <li className="py-3">
                <PickBox
                  checked={shownIds.every((id) => picked.has(id))}
                  some={picked.size > 0}
                  onChange={(on) => setPicked(new Set(on ? shownIds : []))}
                >
                  Select all {shownIds.length}
                </PickBox>
              </li>
            )}
            {shown.map((shop) => (
              <ShopRow
                key={shop.transaction_id}
                shop={shop}
                busy={busy}
                picked={picked.has(shop.transaction_id)}
                onTick={(on) => {
                  setNotice(undefined);
                  tick([shop.transaction_id], on);
                }}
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
      <Floating notice={notice} onNotice={setNotice} problem={problem}>
        {picked.size > 0 && (
          <AssignBar
            count={picked.size}
            what="shop"
            busy={busy}
            onAssign={assign}
            onClear={() => setPicked(new Set())}
          />
        )}
      </Floating>
    </div>
  );
}
