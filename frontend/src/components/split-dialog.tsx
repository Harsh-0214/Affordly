"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, moneyInputValue, parseMoney, readable, shortDate } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { evenShare, restOf } from "@/lib/split";
import { CategoryOptions } from "./category-select";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { MoneyField, SelectField, TextField } from "./ui/field";
import { Icon } from "./ui/icon";

type Transaction = Schemas["TransactionRead"];
type Part = Schemas["PartRead"];
/** Something taken off the purchase: another category, or what a friend pays back. */
type Row = { key: number; friend: boolean; who: string; category: string; amount: string };

const MOST_ROWS = 9;

function rowsOf(parts: Part[]): Row[] {
  return parts.map((part, key) => ({
    key,
    friend: part.owed_by !== null,
    who: part.owed_by ?? "",
    category: part.owed_by === null ? part.category : "",
    amount: moneyInputValue(-part.amount_cents),
  }));
}

/** One line under a purchase that says how it was split. */
export function PartsLine({ parts }: { parts: Part[] }) {
  const { label } = useCategories();
  return (
    <span className="block text-sm font-normal text-ink-soft">
      {parts
        .map(({ amount_cents, category, owed_by, paid_back_on }) => {
          const cents = money(-amount_cents);
          if (owed_by === null) return `${label(category)} ${cents}`;
          return paid_back_on ? `${owed_by} paid back ${cents}` : `${owed_by} owes you ${cents}`;
        })
        .join(", ")}
    </span>
  );
}

/** Take parts off a purchase. The first category keeps whatever is left, so it always adds up. */
export function SplitDialog({
  item,
  onSaved,
  close,
}: {
  item: Transaction;
  onSaved: (text: string) => void;
  close: () => void;
}) {
  const { own, label } = useCategories();
  const { run, busy, error } = useAction();
  const total = -item.amount_cents;
  const isSplit = item.parts.length > 0;
  const first = item.parts.find((part) => part.owed_by === null);
  const sorted = first?.category ?? item.category;
  const [main, setMain] = useState(
    ["uncategorized", "pay", "income", "transfers"].includes(sorted) ? "" : sorted,
  );
  const [rows, setRows] = useState<Row[]>(() =>
    isSplit
      ? rowsOf(item.parts.filter((part) => part !== first))
      : [{ key: 0, friend: false, who: "", category: "", amount: "" }],
  );
  const [problem, setProblem] = useState<string>();
  const amounts = rows.map(({ amount }) => parseMoney(amount));
  // Boxes that are still empty take nothing off yet.
  const rest = restOf(
    total,
    amounts.filter((_, place) => rows[place]!.amount.trim()),
  );
  const friends = rows.filter(({ friend }) => friend).length;
  const name = readable(item.description);

  const change = (key: number, next: Partial<Row>) => {
    setProblem(undefined);
    setRows(rows.map((row) => (row.key === key ? { ...row, ...next } : row)));
  };
  const add = (friend: boolean) =>
    setRows([
      ...rows,
      {
        key: Math.max(-1, ...rows.map(({ key }) => key)) + 1,
        friend,
        who: "",
        category: "",
        amount: "",
      },
    ]);
  // Swaps the empty first row, so a friend is one press away.
  const addFriend = () => {
    const [only] = rows;
    if (rows.length === 1 && only && !only.friend && !only.category && !only.amount) {
      change(only.key, { friend: true });
    } else add(true);
  };
  const splitEvenly = () => {
    const share = moneyInputValue(evenShare(total, friends));
    setProblem(undefined);
    setRows(rows.map((row) => (row.friend ? { ...row, amount: share } : row)));
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    const left = restOf(total, amounts);
    if (left === null) {
      setProblem("Fill in an amount such as 12.50 for each part, or take the part out.");
      return;
    }
    if (left < 0) {
      setProblem(`That is ${money(-left)} more than you paid.`);
      return;
    }
    const parts: Schemas["PartInput"][] = rows.map((row, place) => ({
      amount_cents: amounts[place]!,
      ...(row.friend
        ? { owed_by: row.who.trim() }
        : { category: row.category as Schemas["Category"] }),
    }));
    if (left > 0) parts.unshift({ amount_cents: left, category: main as Schemas["Category"] });
    const saved = await run(() =>
      api<Transaction>(`/transactions/${item.id}/split`, "PUT", { parts }),
    );
    if (!saved) return;
    onSaved(
      friends > 0
        ? `${name} is split. We'll keep track of who owes you, so you don't have to be that friend.`
        : `${name} is split. Every total counts the parts now.`,
    );
    close();
  }

  async function putTogether() {
    let whole: Transaction | undefined;
    const done = await run(async () => {
      whole = await api<Transaction>(`/transactions/${item.id}/split`, "DELETE");
    });
    if (!done || !whole) return;
    onSaved(`${name} is one purchase again, under ${label(whole.category)}.`);
    close();
  }

  return (
    <Dialog
      title={`Split ${name}`}
      about={`${money(total)} on ${shortDate(item.posted_on)}. Take off what was for something else, or what a friend owes you.`}
      close={close}
    >
      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-[1fr_auto] items-end gap-3 rounded-sm bg-tint p-4">
          <SelectField
            label="Mostly for"
            value={main}
            required={rest !== 0}
            onChange={({ target }) => setMain(target.value)}
          >
            <option value="">Pick one</option>
            <CategoryOptions own={own} spendingOnly />
          </SelectField>
          <p aria-live="polite" className="pb-1.5 text-right">
            <span className="block text-sm">What is left</span>
            <strong className={`figure text-xl ${(rest ?? 0) < 0 ? "text-stop" : ""}`}>
              {rest === null ? "?" : money(rest)}
            </strong>
          </p>
        </div>
        <ul className="space-y-4">
          {rows.map((row, place) => (
            <li
              key={row.key}
              className="grid grid-cols-[1fr_7.5rem_2.75rem] items-end gap-x-2 sm:gap-x-3"
            >
              {row.friend ? (
                <TextField
                  label="Who owes you"
                  value={row.who}
                  maxLength={60}
                  autoComplete="off"
                  required
                  onChange={({ target }) => change(row.key, { who: target.value })}
                />
              ) : (
                <SelectField
                  label="Also for"
                  value={row.category}
                  required
                  onChange={({ target }) => change(row.key, { category: target.value })}
                >
                  <option value="">Pick one</option>
                  <CategoryOptions own={own} spendingOnly />
                </SelectField>
              )}
              <MoneyField
                label="Amount"
                value={row.amount}
                required
                onChange={({ target }) => change(row.key, { amount: target.value })}
              />
              <button
                type="button"
                aria-label={`Take out part ${place + 2}`}
                disabled={rows.length === 1}
                onClick={() => setRows(rows.filter(({ key }) => key !== row.key))}
                className="flex size-11 items-center justify-center rounded-sm text-ink-soft hover:bg-canvas hover:text-ink disabled:invisible"
              >
                <Icon name="cross" />
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          {rows.length < MOST_ROWS && (
            <>
              <Button look="secondary" className="px-4!" onClick={addFriend}>
                <Icon name="plus" />A friend owes me
              </Button>
              <Button look="secondary" className="px-4!" onClick={() => add(false)}>
                <Icon name="plus" />
                Another category
              </Button>
            </>
          )}
          {friends > 0 && (
            <Button look="quiet" className="px-2!" onClick={splitEvenly}>
              Split it evenly
            </Button>
          )}
        </div>
        {(problem ?? error) && <ErrorNote>{problem ?? error}</ErrorNote>}
        <div className="flex flex-wrap gap-3 border-t border-line pt-4">
          <Button type="submit" busy={busy}>
            Save the split
          </Button>
          {isSplit && (
            <Button look="quiet" disabled={busy} onClick={putTogether}>
              Make it one purchase again
            </Button>
          )}
        </div>
      </form>
    </Dialog>
  );
}
