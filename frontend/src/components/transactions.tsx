"use client";

import { DropdownMenu } from "radix-ui";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { MONEY_GROUPS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { type OwnCategory, useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi, useRefresh } from "@/lib/hooks";
import { ALL, useMonths } from "@/lib/period";
import { AssignBar, Floating, type Notice, PickBox, undoAction } from "./assign-bar";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { EntryDialog } from "./entry-form";
import { OwedPanel } from "./owed";
import { PeriodBar } from "./period-bar";
import { QuickAdd } from "./quick-add";
import { RefundDialog, RefundsPanel } from "./refunds";
import { type Rule, RuleDialog, type RuleDraft } from "./rule-dialog";
import { rate, type Side, SIDES, Thumbs, type Verdict } from "./sides";
import { SortWithAi } from "./sort-with-ai";
import { PartsLine, SplitDialog } from "./split-dialog";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { SelectField, TextField } from "./ui/field";
import { Confirm } from "./ui/confirm";
import { Dialog } from "./ui/dialog";
import { CategoryIcon, Icon } from "./ui/icon";
import { PageHeader } from "./ui/page";

const PAGE_SIZE = 50;
const MENU_ITEM =
  "flex min-h-11 cursor-pointer items-center rounded-sm px-3 outline-none data-highlighted:bg-tint";

function TransactionRow({
  item,
  account,
  own,
  picked,
  onPick,
  onChange,
  onAdd,
  onEdit,
  onRemove,
  onSplit,
  onRate,
  onReturn,
}: {
  item: Schemas["TransactionRead"];
  /** Named only when there is more than one account to tell apart. */
  account?: string;
  own: OwnCategory[];
  picked: boolean;
  onPick: (picked: boolean) => void;
  onChange: (category: string) => void;
  onAdd: () => void;
  onEdit: () => void;
  onRemove: () => void;
  onSplit: () => void;
  onRate: (verdict: Verdict | null) => void;
  onReturn: () => void;
}) {
  const name = readable(item.description);
  const about = `${name}, ${shortDate(item.posted_on)}`;
  const { refund, side } = item;
  const isSplit = item.parts.length > 0;
  return (
    <li
      className={`-mx-4 flex items-start gap-2 px-4 py-3 transition-colors sm:-mx-7 sm:items-center sm:gap-4 sm:px-7 ${picked ? "bg-tint" : side === "bad" ? "bg-stop-pale/45" : ""}`}
    >
      <PickBox
        label={`Pick ${name}, ${shortDate(item.posted_on)}`}
        checked={picked}
        onChange={onPick}
      />
      <span className="hidden sm:block">
        <CategoryIcon
          category={item.category}
          className={
            side === "bad"
              ? "bg-stop-pale text-stop"
              : side === "good"
                ? "bg-go text-surface"
                : undefined
          }
        />
      </span>
      <div className="min-w-0 grow md:grid md:grid-cols-[1fr_5.5rem_10rem_7rem_2.75rem] md:items-center md:gap-x-3 xl:grid-cols-[1fr_5.5rem_14rem_7.5rem_2.75rem]">
        <div className="flex justify-between gap-4 md:contents">
          <span className="min-w-0 font-semibold break-words md:order-1">
            {name}
            <span className="block text-sm font-normal text-ink-soft">
              {[shortDate(item.posted_on), account, item.is_manual && "typed by you"]
                .filter(Boolean)
                .join(", ")}
            </span>
            {isSplit && <PartsLine parts={item.parts} />}
            {refund && (
              <span
                className={`mt-1 inline-block rounded-sm px-2.5 py-0.5 text-sm ${
                  refund.refunded_on ? "bg-go-pale text-go" : "bg-wait-pale text-wait"
                }`}
              >
                {refund.refunded_on
                  ? `Refunded ${shortDate(refund.refunded_on)}`
                  : `${money(refund.amount_cents)} refund on the way`}
              </span>
            )}
          </span>
          <span
            className={`figure shrink-0 text-right font-bold md:order-4 ${
              item.amount_cents > 0 ? "text-go" : side === "bad" ? "text-stop" : ""
            }`}
          >
            {item.amount_cents > 0 && "+"}
            {money(item.amount_cents)}
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between gap-2 md:contents">
          <span className="-ml-3 flex w-22 shrink-0 md:order-2 md:ml-0">
            {side && <Thumbs side={side} about={about} onRate={onRate} />}
          </span>
          {isSplit ? (
            <button
              type="button"
              aria-label={`${item.parts.length === 1 ? "Owed to you" : `Split in ${item.parts.length}`}: change ${name}, ${shortDate(item.posted_on)}`}
              onClick={onSplit}
              className="min-h-11 w-full max-w-60 rounded-sm bg-tint px-4 text-left text-sm font-semibold hover:bg-tint-deep md:order-3 md:max-w-none"
            >
              {item.parts.length === 1 ? "Owed to you" : `Split in ${item.parts.length}`}
            </button>
          ) : (
            <select
              aria-label={`Category for ${name}, ${shortDate(item.posted_on)}`}
              value={item.category}
              onChange={({ target }) =>
                target.value === ADD_CATEGORY ? onAdd() : onChange(target.value)
              }
              className={`chevron min-h-11 w-full max-w-60 rounded-sm border px-4 text-sm md:order-3 md:max-w-none ${
                item.category === "uncategorized"
                  ? "border-accent bg-tint font-semibold"
                  : "border-transparent bg-canvas hover:border-line-strong"
              }`}
            >
              <option value={ADD_CATEGORY}>+ Add your own category</option>
              <CategoryOptions own={own} />
            </select>
          )}
          <DropdownMenu.Root>
            <DropdownMenu.Trigger
              aria-label={`More for ${name}, ${shortDate(item.posted_on)}`}
              className="-mr-2 flex size-11 shrink-0 items-center justify-center rounded-sm text-ink-soft hover:bg-canvas hover:text-ink md:order-5 md:mr-0"
            >
              <Icon name="more" />
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                align="end"
                className="z-30 min-w-40 animate-pop rounded-sm border border-line-strong bg-surface p-1 shadow-lg"
              >
                {item.amount_cents < 0 && (
                  <DropdownMenu.Item onSelect={onSplit} className={MENU_ITEM}>
                    {isSplit ? "Change the split" : "Split it"}
                  </DropdownMenu.Item>
                )}
                {side && !refund?.refunded_on && (
                  <DropdownMenu.Item onSelect={onReturn} className={MENU_ITEM}>
                    {refund ? "Change the refund" : "I returned it"}
                  </DropdownMenu.Item>
                )}
                {item.is_manual && (
                  <DropdownMenu.Item onSelect={onEdit} className={MENU_ITEM}>
                    Edit
                  </DropdownMenu.Item>
                )}
                <DropdownMenu.Item onSelect={onRemove} className={`${MENU_ITEM} text-stop`}>
                  Delete
                </DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </div>
      </div>
    </li>
  );
}

/** What is chosen: single rows, or everything that matches apart from what was cleared. */
type Pick = { list: string; all: boolean; on: Set<string>; off: Set<string> };

const samePhrase = (one: string, other: string) =>
  one.trim().toLowerCase() === other.trim().toLowerCase();

export function Transactions() {
  const router = useRouter();
  const params = useSearchParams();
  const refresh = useRefresh();
  const { own, label } = useCategories();
  const [adding, setAdding] = useState<Schemas["TransactionRead"]>();
  const [entry, setEntry] = useState<Schemas["TransactionRead"] | "new">();
  const [splitting, setSplitting] = useState<Schemas["TransactionRead"]>();
  const [returning, setReturning] = useState<Schemas["TransactionRead"]>();
  const [removing, setRemoving] = useState<Schemas["TransactionRead"]>();
  const months = useMonths().data?.months ?? [];
  const category = params.get("category") ?? "";
  const search = params.get("search") ?? "";
  const chosenMonth = params.get("month") ?? "";
  const month = chosenMonth === ALL ? "" : chosenMonth;
  const accountId = params.get("account") ?? "";
  const side = params.get("side") ?? "";
  const accounts = useApi<Schemas["AccountList"]>("/accounts").data?.accounts ?? [];
  const page = Math.max(0, Number(params.get("page")) || 0);
  const [draft, setDraft] = useState(search);
  const [notice, setNotice] = useState<Notice>();
  const [problem, setProblem] = useState<string>();
  const rules = useApi<Schemas["RuleList"]>("/rules").data?.rules ?? [];
  const [rule, setRule] = useState<RuleDraft>();
  const [asRule, setAsRule] = useState(false);
  const bulk = useAction();

  function show(next: {
    category?: string;
    month?: string;
    account?: string;
    side?: string;
    search?: string;
    page?: number;
  }) {
    const query = new URLSearchParams();
    const wanted = { category, month, account: accountId, side, search, page: 0, ...next };
    if (wanted.category) query.set("category", wanted.category);
    if (wanted.month) query.set("month", wanted.month);
    if (wanted.account) query.set("account", wanted.account);
    if (wanted.side) query.set("side", wanted.side);
    if (wanted.search) query.set("search", wanted.search);
    if (wanted.page) query.set("page", String(wanted.page));
    router.replace(`/spending${query.size ? `?${query}` : ""}`, { scroll: Boolean(next.page) });
  }

  useEffect(() => {
    if (draft === search) return;
    const timer = setTimeout(() => show({ search: draft }), 300);
    return () => clearTimeout(timer);
  });

  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(page * PAGE_SIZE),
  });
  if (category) query.set("category", category);
  if (month) query.set("month", month);
  if (accountId) query.set("account_id", accountId);
  if (side) query.set("side", side);
  if (search) query.set("search", search);
  const { data, error, mutate } = useApi<Schemas["TransactionList"]>(`/transactions?${query}`);

  // Another filter is another list, so whatever was chosen in the last one no longer counts.
  const list = [category, month, accountId, side, search].join("|");
  const [lastPick, setPick] = useState<Pick>();
  const pick =
    lastPick?.list === list
      ? lastPick
      : { list, all: false, on: new Set<string>(), off: new Set<string>() };
  const isPicked = (id: string) => (pick.all ? !pick.off.has(id) : pick.on.has(id));
  const pickCount = pick.all ? (data?.total ?? 0) - pick.off.size : pick.on.size;
  const hasPick = pick.all || pick.on.size > 0;
  const phrase = search.trim();
  const ruleFor = phrase.length >= 3 && phrase.length <= 60 ? phrase : undefined;
  const clearPick = () => {
    setPick(undefined);
    setAsRule(false);
  };

  function pickRows(ids: string[], picked: boolean) {
    const [on, off] = [new Set(pick.on), new Set(pick.off)];
    for (const id of ids) {
      (picked ? on : off).add(id);
      (picked ? off : on).delete(id);
    }
    setNotice(undefined);
    setPick({ ...pick, on, off });
  }

  function pickAll(off = new Set<string>()) {
    setNotice(undefined);
    setPick({ list, all: true, on: new Set(), off });
  }

  const pickedRows = () =>
    pick.all
      ? {
          filter: {
            category: category || null,
            month: month || null,
            account_id: accountId || null,
            side: (side || null) as Side | null,
            search: search || null,
          },
          except_ids: [...pick.off],
          expected: data?.total,
        }
      : { ids: [...pick.on] };

  async function rateRows(
    rows: Parameters<typeof rate>[0],
    verdict: Verdict | null,
    name?: string,
  ) {
    setProblem(undefined);
    await bulk.run(async () => {
      const said = await rate(rows, verdict, name).catch(async (caught) => {
        setNotice(undefined);
        await refresh();
        throw caught;
      });
      if (!name) clearPick();
      setNotice(said);
    });
  }

  async function assign(chosen: string, name: string) {
    if (asRule && ruleFor) {
      const same = rules.find(({ text }) => samePhrase(text, ruleFor));
      setRule(
        same
          ? { ...same, category: chosen, was: label(same.category) }
          : { text: ruleFor, category: chosen },
      );
      return;
    }
    await bulk.run(async () => {
      const { updated, by_hand, change_id, still_split } = await api<Schemas["BulkUpdated"]>(
        "/transactions/bulk",
        "POST",
        {
          category: chosen,
          ...pickedRows(),
        } satisfies Partial<Schemas["BulkUpdate"]>,
      ).catch(async (caught) => {
        await refresh();
        throw caught;
      });
      clearPick();
      setNotice({
        text: `${plural(updated, "transaction")} now ${updated === 1 ? "counts" : "count"} as ${name}${by_hand > 0 && updated > 1 ? `, including ${by_hand} you set yourself` : ""}.${still_split > 0 ? ` ${plural(still_split, "split purchase")} stayed as you split ${still_split === 1 ? "it" : "them"}.` : ""}`,
        action: undoAction(change_id),
      });
    });
  }

  function ruleSaved({ id, text, count }: Rule, name: string) {
    clearPick();
    setNotice({
      text: `Anything that says “${text}” now counts as ${name}, new ones too. ${plural(count, "transaction")} sorted.`,
      action: rule?.id ? undefined : undoAction(id),
    });
  }

  async function changeOne(
    item: Schemas["TransactionRead"],
    chosen: string,
    name: string,
    scope?: "shop",
  ): Promise<Notice> {
    const changed = await api<Schemas["CategoryChanged"]>(
      `/transactions/${item.id}/category`,
      "PATCH",
      { category: chosen, scope },
    );
    const { updated, others } = changed;
    if (changed.scope === "one") {
      return {
        text: `It now counts as ${name}. ${
          changed.had_rule ? "Just this one: the rest still follow your rule." : "Just this one."
        }`,
        action:
          others > 0
            ? {
                label: `Do the same for the other ${others}`,
                run: () => changeOne(item, chosen, name, "shop"),
              }
            : undefined,
      };
    }
    const many = updated > 1;
    return {
      text: `${many ? `${plural(updated, "purchase")} from this shop` : "It"} now ${many ? "count" : "counts"} as ${name}. We'll remember that for next time.`,
    };
  }

  async function setCategory(
    item: Schemas["TransactionRead"],
    chosen: string,
    name = label(chosen),
  ) {
    setProblem(undefined);
    try {
      setNotice(await changeOne(item, chosen, name));
      await refresh();
    } catch (caught) {
      setNotice(undefined);
      setProblem(messageFrom(caught));
    }
  }

  const filtered = Boolean(category || search || accountId || month || side);
  const pages = data ? Math.ceil(data.total / PAGE_SIZE) : 0;

  const pageIds = data?.items.map(({ id }) => id) ?? [];
  const wholePage = pageIds.length > 0 && pageIds.every(isPicked);

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title="Transactions">
          Every purchase and deposit. A minus is money out. A green plus is money in.
        </PageHeader>
        <Button className="mb-7" onClick={() => setEntry("new")}>
          <Icon name="plus" />
          Add
        </Button>
      </div>
      {!category && !search && !side && (
        <>
          <RefundsPanel onBack={(text) => setNotice({ text })} />
          <OwedPanel onPaid={(text) => setNotice({ text })} />
        </>
      )}
      <PeriodBar
        months={months}
        value={month || ALL}
        onPick={(period) => show({ month: period === ALL ? "" : period })}
      />
      <div className="mt-4 mb-6 grid grid-cols-2 gap-x-3 gap-y-4 sm:gap-4 xl:grid-cols-4">
        <TextField
          label="Search"
          type="search"
          value={draft}
          maxLength={80}
          onChange={(event) => setDraft(event.target.value)}
        />
        <SelectField
          label="Account"
          value={accountId}
          onChange={(event) => show({ account: event.target.value })}
        >
          <option value="">All accounts</option>
          {MONEY_GROUPS.map(({ id, title, kinds }) => {
            const mine = accounts.filter(({ kind }) => kinds.includes(kind));
            return (
              mine.length > 0 && (
                <optgroup key={id} label={title}>
                  {mine.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
                </optgroup>
              )
            );
          })}
        </SelectField>
        <SelectField
          label="Category"
          value={category}
          onChange={(event) => show({ category: event.target.value })}
        >
          <option value="">All categories</option>
          <CategoryOptions own={own} />
        </SelectField>
        <SelectField
          label="How it felt"
          value={side}
          onChange={(event) => show({ side: event.target.value })}
        >
          <option value="">Any</option>
          {SIDES.map(({ side: key, label: name }) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </SelectField>
      </div>
      {adding && (
        <CategoryDialog
          forWhat={readable(adding.description)}
          close={() => setAdding(undefined)}
          onSaved={async ({ key, name }) => {
            await setCategory(adding, key, name);
            setAdding(undefined);
          }}
        />
      )}
      {entry === "new" && <QuickAdd close={() => setEntry(undefined)} />}
      {entry && entry !== "new" && <EntryDialog entry={entry} close={() => setEntry(undefined)} />}
      {returning && (
        <RefundDialog
          item={returning}
          onSaved={(text) => setNotice({ text })}
          close={() => setReturning(undefined)}
        />
      )}
      {splitting && (
        <SplitDialog
          item={splitting}
          onSaved={(text) => setNotice({ text })}
          close={() => setSplitting(undefined)}
        />
      )}
      {removing && (
        <Dialog title="Delete this transaction?" close={() => setRemoving(undefined)}>
          <Confirm
            title="Delete this transaction"
            confirmLabel="Delete"
            action={async () => {
              await api(`/transactions/${removing.id}`, "DELETE");
              setRemoving(undefined);
              clearPick();
              setNotice({ text: `${readable(removing.description)} is deleted.` });
            }}
            close={() => setRemoving(undefined)}
          >
            {readable(removing.description)}, {money(removing.amount_cents)} on{" "}
            {shortDate(removing.posted_on)}.{" "}
            {!removing.is_manual && "Importing the same statement again will bring it back."}
          </Confirm>
        </Dialog>
      )}
      {rule && (
        <RuleDialog
          draft={rule}
          leaveAlone={[...pick.off]}
          onSaved={ruleSaved}
          close={() => setRule(undefined)}
        />
      )}

      {error ? (
        <LoadFailed error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading what="your transactions" />
      ) : data.total === 0 && filtered ? (
        <p className="rounded-md bg-surface p-6">
          {category === "uncategorized" && !search && !accountId && !month && !side
            ? "All sorted. Every purchase has a category."
            : "Nothing matches those filters."}{" "}
          <Button
            look="quiet"
            onClick={() => {
              setDraft("");
              show({ category: "", month: "", account: "", side: "", search: "" });
            }}
          >
            Show everything
          </Button>
        </p>
      ) : data.total === 0 ? (
        <EmptyState
          title="No transactions yet"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>Import your statements and your purchases will be listed here.</p>
        </EmptyState>
      ) : (
        <>
          {category === "uncategorized" && <SortWithAi onDone={(text) => setNotice({ text })} />}
          <p className="mb-2 text-sm text-ink-soft">
            {plural(data.total, "transaction")}
            {filtered && (
              <>
                {": "}
                <strong className="text-ink">{money(data.out_cents)} out</strong>
                {data.in_cents > 0 && ` and ${money(data.in_cents)} in`}
              </>
            )}
            . Give a purchase a thumb up or down, and we show you where it goes wrong.
          </p>
          <div className="overflow-hidden rounded-md bg-surface px-4 sm:px-7">
            <div className="flex flex-wrap items-center gap-x-6 border-b border-line py-3">
              <PickBox
                checked={wholePage}
                some={pageIds.some(isPicked)}
                onChange={(on) => (on ? pickRows(pageIds, true) : clearPick())}
              >
                {pages > 1 ? "Select all on this page" : `Select all ${data.total}`}
              </PickBox>
              {filtered && pages > 1 && !hasPick && (
                <Button
                  look="quiet"
                  className="px-0! text-left! sm:-my-2"
                  onClick={() => pickAll()}
                >
                  Select all {data.total} that match
                </Button>
              )}
            </div>
            <ul className="stagger divide-y divide-line">
              {data.items.map((item) => (
                <TransactionRow
                  key={item.id}
                  item={item}
                  account={
                    accounts.length > 1 && !accountId
                      ? accounts.find(({ id }) => id === item.account_id)?.name
                      : undefined
                  }
                  own={own}
                  picked={isPicked(item.id)}
                  onPick={(on) => pickRows([item.id], on)}
                  onChange={(chosen) => setCategory(item, chosen)}
                  onAdd={() => setAdding(item)}
                  onEdit={() => setEntry(item)}
                  onRemove={() => setRemoving(item)}
                  onSplit={() => setSplitting(item)}
                  onRate={(verdict) =>
                    rateRows({ ids: [item.id] }, verdict, readable(item.description))
                  }
                  onReturn={() => setReturning(item)}
                />
              ))}
            </ul>
          </div>
          {pages > 1 && (
            <nav aria-label="Pages" className="mt-6 flex items-center justify-between gap-4">
              <Button
                look="secondary"
                disabled={page === 0}
                onClick={() => show({ page: page - 1 })}
              >
                Newer
              </Button>
              <span className="text-sm">
                Page {page + 1} of {pages}
              </span>
              <Button
                look="secondary"
                disabled={page + 1 >= pages}
                onClick={() => show({ page: page + 1 })}
              >
                Older
              </Button>
            </nav>
          )}
        </>
      )}
      <Floating notice={notice} onNotice={setNotice} problem={bulk.error ?? problem}>
        {hasPick && data && (
          <AssignBar
            count={pickCount}
            all={filtered && pages > 1 && pickCount < data.total ? data.total : undefined}
            onAll={() => pickAll()}
            what="transaction"
            busy={bulk.busy}
            ruleFor={ruleFor}
            asRule={asRule}
            onAsRule={(on) => {
              setAsRule(on);
              // A rule is for everything that says it, apart from what was cleared.
              if (on) pickAll(pick.off);
            }}
            onAssign={assign}
            onRate={(verdict) => rateRows(pickedRows(), verdict)}
            onClear={clearPick}
          />
        )}
      </Floating>
    </div>
  );
}
