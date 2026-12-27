"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { type OwnCategory, useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { CardPaymentsNote } from "./card-payments-note";
import { AssignBar, Floating, type Notice, PickBox, undoAction } from "./assign-bar";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { RuleDialog } from "./rule-dialog";
import { SortWithAi } from "./sort-with-ai";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { TextField } from "./ui/field";
import { PageHeader } from "./ui/page";

type Shop = Schemas["UnsortedShopRead"];

/** The most one request takes. */
const MAX_PICKED = 1000;

/** The usual answers, one press each. Everything else is in the list beside them. */
const QUICK = ["groceries", "dining", "shopping", "transport", "entertainment"];
const QUICK_FOR_PEOPLE = ["housing", "giving", "dining", "transfers"];
const TO_A_PERSON = /transfer|virement/i;
const MOST_OWN = 3;

/** Our guess first, then their own categories, then the usual ones. */
function answers(shop: Shop, own: OwnCategory[]): string[] {
  const usual = TO_A_PERSON.test(shop.description) ? QUICK_FOR_PEOPLE : QUICK;
  const mine = own.slice(0, MOST_OWN).map(({ key }) => key);
  return [...new Set([...(shop.suggested ? [shop.suggested] : []), ...mine, ...usual])];
}

/** A word that many of these shops share, so one rule can do all the work. */
function SharedWord({ text, shops, onSort }: { text: string; shops: number; onSort: () => void }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-md bg-tint p-5 sm:px-7">
      <p className="min-w-0">
        <strong>{plural(shops, "shop")}</strong> here say &ldquo;{text}&rdquo;. Want to sort them
        all in one go? You can leave any of them out.
      </p>
      <Button look="primary" onClick={onSort}>
        Sort every &ldquo;{text}&rdquo;
      </Button>
    </li>
  );
}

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
        {answers(shop, own).map((key) => (
          <button
            key={key}
            type="button"
            disabled={busy}
            onClick={() => onPick(key)}
            className={`min-h-11 rounded-sm border px-3.5 text-sm font-semibold transition-colors hover:border-accent disabled:opacity-60 ${
              key === shop.suggested
                ? "border-accent bg-tint hover:bg-tint-deep"
                : "border-line-strong bg-surface hover:bg-tint"
            }`}
          >
            {key === shop.suggested ? `${label(key)}?` : label(key)}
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

/** Every guess of ours in one press, for whoever thinks they look right. */
function Guesses({
  shops,
  busy,
  onAccept,
}: {
  shops: Shop[];
  busy: boolean;
  onAccept: () => void;
}) {
  const { label } = useCategories();
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-md bg-tint p-5 sm:px-7">
      <div className="min-w-0 grow basis-64">
        <p>
          We have a hunch about <strong>{plural(shops.length, "shop")}</strong> here. Look right?
        </p>
        <ul className="mt-1.5 flex flex-wrap gap-x-5 gap-y-0.5 text-sm">
          {shops.map((shop) => (
            <li key={shop.transaction_id}>
              {readable(shop.description)}: <strong>{label(shop.suggested!)}</strong>
            </li>
          ))}
        </ul>
      </div>
      <Button busy={busy} onClick={onAccept}>
        Accept all {shops.length}
      </Button>
    </li>
  );
}

export function useUnsorted() {
  return useApi<Schemas["UnsortedList"]>("/transactions/unsorted");
}

/** The few shops we did not recognise. One answer sorts every purchase there, now and later. */
export function SortShops() {
  const { data, error, mutate } = useUnsorted();
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="shops to sort" />;
  return (
    <div>
      <PageHeader title="Sort the rest">
        We sort purchases on our own. These are the shops we did not know. Answer once for each and
        we remember it for every purchase there. Or tick a bunch and sort them in one go.
      </PageHeader>
      <CardPaymentsNote />
      <ShopsToSort data={data}>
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
      </ShopsToSort>
    </div>
  );
}

/** The list itself, on its own page and right after an import. */
export function ShopsToSort({
  data,
  most = Infinity,
  children,
}: {
  data: Schemas["UnsortedList"];
  /** Show no more than this many until someone asks for the rest. */
  most?: number;
  /** Shown once nothing is left. */
  children: ReactNode;
}) {
  const { label } = useCategories();
  const { run, busy, error: problem } = useAction();
  const [adding, setAdding] = useState<Shop>();
  const [word, setWord] = useState<string>();
  const [notice, setNotice] = useState<Notice>();
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState(new Set<string>());
  const [all, setAll] = useState(false);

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

  const guessed = shown.filter(({ suggested }) => suggested).slice(0, MAX_PICKED);
  const listed = all || wanted ? shown : shown.slice(0, most);

  const accept = () =>
    run(async () => {
      const { updated, change_id } = await api<Schemas["BulkUpdated"]>(
        "/transactions/bulk/shops",
        "POST",
        {
          answers: guessed.map(({ transaction_id, suggested }) => ({
            transaction_id,
            category: suggested!,
          })),
        } satisfies Schemas["ShopAnswers"],
      );
      setNotice({
        text: `${plural(guessed.length, "shop")} (${plural(updated, "purchase")}) sorted just like that. We'll remember them.`,
        action: undoAction(change_id),
      });
      setPicked(new Set());
    });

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
      {data.shops.length === 0 ? (
        children
      ) : (
        <>
          <ul className="mb-4 space-y-3 empty:hidden">
            {data.shared_words.map(({ text, shops }) => (
              <SharedWord key={text} text={text} shops={shops} onSort={() => setWord(text)} />
            ))}
            {guessed.length > 1 && <Guesses shops={guessed} busy={busy} onAccept={accept} />}
          </ul>
          <SortWithAi onDone={(text) => setNotice({ text })} />
          {(most === Infinity || data.shops.length > most || search) && (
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
          )}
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
            {listed.map((shop) => (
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
          {listed.length < shown.length && (
            <Button look="secondary" className="mt-3" onClick={() => setAll(true)}>
              Show the other {shown.length - listed.length}
            </Button>
          )}
        </>
      )}
      {word && (
        <RuleDialog
          draft={{ text: word, category: "" }}
          close={() => setWord(undefined)}
          onSaved={(rule, name) => {
            setPicked(new Set());
            setNotice({
              text: `Everything that says “${rule.text}” now counts as ${name}. New ones too.`,
            });
          }}
        />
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
