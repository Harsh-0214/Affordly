"use client";

import { DropdownMenu } from "radix-ui";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { MONEY_GROUPS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { type OwnCategory, useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useApi, useRefresh } from "@/lib/hooks";
import { ALL, useMonths } from "@/lib/period";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { EntryDialog } from "./entry-form";
import { PeriodBar } from "./period-bar";
import { SortWithAi } from "./sort-with-ai";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading, SuccessNote } from "./ui/feedback";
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
  onChange,
  onAdd,
  onEdit,
  onRemove,
}: {
  item: Schemas["TransactionRead"];
  /** Named only when there is more than one account to tell apart. */
  account?: string;
  own: OwnCategory[];
  onChange: (category: string) => void;
  onAdd: () => void;
  onEdit: () => void;
  onRemove: () => void;
}) {
  const name = readable(item.description);
  return (
    <li className="flex items-start gap-4 py-3 sm:items-center">
      <CategoryIcon category={item.category} />
      <div className="min-w-0 grow sm:grid sm:grid-cols-[1fr_4rem_14rem_7.5rem_2.75rem] sm:items-center sm:gap-x-4">
        <div className="flex justify-between gap-4 sm:contents">
          <span className="min-w-0 font-semibold break-words sm:order-1">
            {name}
            {(account ?? item.is_manual) && (
              <span className="block text-sm font-normal text-ink-soft">
                {[account, item.is_manual && "typed by you"].filter(Boolean).join(", ")}
              </span>
            )}
          </span>
          <span
            className={`figure shrink-0 text-right font-bold sm:order-4 ${item.amount_cents > 0 ? "text-go" : ""}`}
          >
            {item.amount_cents > 0 && "+"}
            {money(item.amount_cents)}
          </span>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 sm:contents">
          <span className="shrink-0 text-sm text-ink-soft sm:order-2">
            {shortDate(item.posted_on)}
          </span>
          <select
            aria-label={`Category for ${name}, ${shortDate(item.posted_on)}`}
            value={item.category}
            onChange={({ target }) =>
              target.value === ADD_CATEGORY ? onAdd() : onChange(target.value)
            }
            className={`chevron min-h-11 w-full max-w-60 rounded-sm border px-4 text-sm sm:order-3 sm:max-w-none ${
              item.category === "uncategorized"
                ? "border-accent bg-tint font-semibold"
                : "border-transparent bg-canvas hover:border-line-strong"
            }`}
          >
            <option value={ADD_CATEGORY}>+ Add your own category</option>
            <CategoryOptions own={own} />
          </select>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger
              aria-label={`More for ${name}, ${shortDate(item.posted_on)}`}
              className="-mr-2 flex size-11 shrink-0 items-center justify-center rounded-sm text-ink-soft hover:bg-canvas hover:text-ink sm:order-5 sm:mr-0"
            >
              <Icon name="more" />
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                align="end"
                className="z-30 min-w-40 animate-pop rounded-sm border border-line-strong bg-surface p-1 shadow-lg"
              >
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

export function Transactions() {
  const router = useRouter();
  const params = useSearchParams();
  const refresh = useRefresh();
  const { own, label } = useCategories();
  const [adding, setAdding] = useState<Schemas["TransactionRead"]>();
  const [entry, setEntry] = useState<Schemas["TransactionRead"] | "new">();
  const [removing, setRemoving] = useState<Schemas["TransactionRead"]>();
  const months = useMonths().data?.months ?? [];
  const category = params.get("category") ?? "";
  const search = params.get("search") ?? "";
  const chosenMonth = params.get("month") ?? "";
  const month = chosenMonth === ALL ? "" : chosenMonth;
  const accountId = params.get("account") ?? "";
  const accounts = useApi<Schemas["AccountList"]>("/accounts").data?.accounts ?? [];
  const page = Math.max(0, Number(params.get("page")) || 0);
  const [draft, setDraft] = useState(search);
  const [notice, setNotice] = useState<string>();
  const [problem, setProblem] = useState<string>();

  function show(next: {
    category?: string;
    month?: string;
    account?: string;
    search?: string;
    page?: number;
  }) {
    const query = new URLSearchParams();
    const wanted = { category, month, account: accountId, search, page: 0, ...next };
    if (wanted.category) query.set("category", wanted.category);
    if (wanted.month) query.set("month", wanted.month);
    if (wanted.account) query.set("account", wanted.account);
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
  if (search) query.set("search", search);
  const { data, error, mutate } = useApi<Schemas["TransactionList"]>(`/transactions?${query}`);

  async function setCategory(
    item: Schemas["TransactionRead"],
    chosen: string,
    name = label(chosen),
  ) {
    setProblem(undefined);
    try {
      const { updated } = await api<Schemas["CategoryUpdated"]>(
        `/transactions/${item.id}/category`,
        "PATCH",
        { category: chosen },
      );
      const others = updated > 1 ? `${plural(updated, "purchase")} from this merchant` : "It";
      setNotice(
        `${others} now ${updated > 1 ? "count" : "counts"} as ${name}. We will remember this next time.`,
      );
      await refresh();
    } catch (caught) {
      setNotice(undefined);
      setProblem(messageFrom(caught));
    }
  }

  const filtered = Boolean(category || search || accountId || month);
  const pages = data ? Math.ceil(data.total / PAGE_SIZE) : 0;

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title="Transactions">
          Every purchase and deposit. A minus is money out. A green plus is money in.
        </PageHeader>
        <Button className="mb-7" onClick={() => setEntry("new")}>
          <Icon name="plus" />
          Add
        </Button>
      </div>
      <PeriodBar
        months={months}
        value={month || ALL}
        onPick={(period) => show({ month: period === ALL ? "" : period })}
      />
      <div className="mt-4 mb-6 grid gap-4 sm:grid-cols-3">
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
      {entry && (
        <EntryDialog
          entry={entry === "new" ? undefined : entry}
          close={() => setEntry(undefined)}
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
              setNotice(`${readable(removing.description)} is deleted.`);
            }}
            close={() => setRemoving(undefined)}
          >
            {readable(removing.description)}, {money(removing.amount_cents)} on{" "}
            {shortDate(removing.posted_on)}.{" "}
            {!removing.is_manual && "Importing the same statement again will bring it back."}
          </Confirm>
        </Dialog>
      )}
      <div className="mb-4 empty:hidden">
        {notice && <SuccessNote>{notice}</SuccessNote>}
        {problem && <ErrorNote>{problem}</ErrorNote>}
      </div>

      {error ? (
        <LoadFailed error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading what="your transactions" />
      ) : data.total === 0 && filtered ? (
        <p className="rounded-md bg-surface p-6">
          {category === "uncategorized" && !search && !accountId && !month
            ? "All sorted. Every purchase has a category."
            : "Nothing matches those filters."}{" "}
          <Button
            look="quiet"
            onClick={() => {
              setDraft("");
              show({ category: "", month: "", account: "", search: "" });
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
          {category === "uncategorized" && <SortWithAi onDone={setNotice} />}
          <p className="mb-2 text-sm text-ink-soft">
            {plural(data.total, "transaction")}
            {filtered && (
              <>
                {": "}
                <strong className="text-ink">{money(data.out_cents)} out</strong>
                {data.in_cents > 0 && ` and ${money(data.in_cents)} in`}
              </>
            )}
            . Change a category once and we remember it for that shop.
          </p>
          <ul className="stagger divide-y divide-line rounded-md bg-surface px-4 sm:px-7">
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
                onChange={(chosen) => setCategory(item, chosen)}
                onAdd={() => setAdding(item)}
                onEdit={() => setEntry(item)}
                onRemove={() => setRemoving(item)}
              />
            ))}
          </ul>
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
    </>
  );
}
