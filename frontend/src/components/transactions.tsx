"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { MONEY_GROUPS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { type OwnCategory, useCategories } from "@/lib/categories";
import { money, monthAndYear, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi, useRefresh } from "@/lib/hooks";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading, SuccessNote } from "./ui/feedback";
import { SelectField, TextField } from "./ui/field";
import { PageHeader } from "./ui/page";

const PAGE_SIZE = 50;

function TransactionRow({
  item,
  account,
  own,
  onChange,
  onAdd,
}: {
  item: Schemas["TransactionRead"];
  /** Named only when there is more than one account to tell apart. */
  account?: string;
  own: OwnCategory[];
  onChange: (category: string) => void;
  onAdd: () => void;
}) {
  const name = readable(item.description);
  return (
    <li className="py-3 sm:grid sm:grid-cols-[4.5rem_1fr_15rem_7.5rem] sm:items-center sm:gap-x-4">
      <div className="flex justify-between gap-4 sm:contents">
        <span className="min-w-0 break-words sm:order-2">
          {name}
          {account && <span className="block text-sm text-ink-soft">{account}</span>}
        </span>
        <span
          className={`figure shrink-0 text-right font-bold sm:order-4 ${item.amount_cents > 0 ? "text-go" : ""}`}
        >
          {item.amount_cents > 0 && "+"}
          {money(item.amount_cents)}
        </span>
      </div>
      <div className="mt-2 flex items-center justify-between gap-4 sm:contents">
        <span className="shrink-0 text-sm text-ink-soft sm:order-1">
          {shortDate(item.posted_on)}
        </span>
        <select
          aria-label={`Category for ${name}, ${shortDate(item.posted_on)}`}
          value={item.category}
          onChange={({ target }) =>
            target.value === ADD_CATEGORY ? onAdd() : onChange(target.value)
          }
          className={`chevron min-h-11 w-full max-w-60 rounded-full border px-4 text-sm sm:order-3 sm:max-w-none ${
            item.category === "uncategorized"
              ? "border-accent bg-mint font-semibold"
              : "border-line-strong bg-surface"
          }`}
        >
          <option value={ADD_CATEGORY}>+ Add your own category</option>
          <CategoryOptions own={own} />
        </select>
      </div>
    </li>
  );
}

function SortWithAi({ onDone }: { onDone: (notice: string) => void }) {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const { run, busy, error } = useAction();
  if (!me?.ai_available || !me.ai_enabled) return null;

  const sort = () =>
    run(async () => {
      const { updated } = await api<Schemas["CategoryUpdated"]>(
        "/transactions/sort-with-ai",
        "POST",
      );
      onDone(
        updated > 0
          ? `The AI helper sorted ${plural(updated, "purchase")}. Change any that look wrong.`
          : "The AI helper was not sure about any of these, so nothing changed.",
      );
    });

  return (
    <div className="mb-4 rounded-md bg-surface p-5">
      <p className="mb-3 max-w-prose">
        The AI helper can suggest categories. It sees only the shop names. E-transfers are left out.
      </p>
      <Button look="secondary" busy={busy} onClick={sort}>
        {busy ? "Sorting" : "Sort these with AI"}
      </Button>
      {error && (
        <div className="mt-3">
          <ErrorNote>{error}</ErrorNote>
        </div>
      )}
    </div>
  );
}

export function Transactions() {
  const router = useRouter();
  const params = useSearchParams();
  const refresh = useRefresh();
  const { own, label } = useCategories();
  const [adding, setAdding] = useState<Schemas["TransactionRead"]>();
  const months =
    useApi<Schemas["OverviewResponse"]>("/insights/overview").data?.insights?.months ?? [];
  const category = params.get("category") ?? "";
  const search = params.get("search") ?? "";
  const month = params.get("month") ?? "";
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
      <PageHeader title="Spending">
        Every purchase and deposit. A minus is money out. A green plus is money in.
      </PageHeader>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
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
          label="Month"
          value={month}
          onChange={(event) => show({ month: event.target.value })}
        >
          <option value="">All months</option>
          {months.map((value) => (
            <option key={value} value={value}>
              {monthAndYear(value)}
            </option>
          ))}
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
              Import statements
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
          <ul className="stagger divide-y divide-line rounded-md bg-surface px-4 sm:px-6">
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
