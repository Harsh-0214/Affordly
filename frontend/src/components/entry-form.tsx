"use client";

import Link from "next/link";
import { type FormEvent, useRef, useState } from "react";
import { OWED_KINDS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, moneyInputValue, parseMoney, today } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { CategoryOptions } from "./category-select";
import { Button, buttonClass } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote, SuccessNote } from "./ui/feedback";
import { MoneyField, SelectField, TextField } from "./ui/field";

type Entry = Schemas["TransactionRead"];

export function Direction({ out, onChange }: { out: boolean; onChange: (out: boolean) => void }) {
  return (
    <div role="group" aria-label="Direction" className="grid grid-cols-2 rounded-sm bg-canvas p-1">
      {[true, false].map((isOut) => (
        <button
          key={String(isOut)}
          type="button"
          aria-pressed={out === isOut}
          onClick={() => onChange(isOut)}
          className={`min-h-11 rounded-sm font-semibold transition-colors ${
            out === isOut ? "bg-surface text-ink shadow-sm" : "text-ink-soft hover:text-ink"
          }`}
        >
          {isOut ? "Money out" : "Money in"}
        </button>
      ))}
    </div>
  );
}

/** Money has to come out of somewhere. */
export function NoAccounts({ close }: { close: () => void }) {
  return (
    <Dialog title="Add an account first" about="Every entry belongs to an account." close={close}>
      <div className="flex flex-wrap gap-3">
        <Link href="/accounts" onClick={close} className={buttonClass()}>
          Go to Accounts
        </Link>
        <Link href="/import" onClick={close} className={buttonClass("secondary")}>
          Import files
        </Link>
      </div>
    </Dialog>
  );
}

/** Type in one purchase or deposit, the way you would add a row to a spreadsheet. */
export function EntryDialog({ entry, close }: { entry?: Entry; close: () => void }) {
  const accounts = useApi<Schemas["AccountList"]>("/accounts").data?.accounts;
  const { own, label } = useCategories();
  const { run, busy, error } = useAction();
  const [out, setOut] = useState(!entry || entry.amount_cents < 0);
  const [problem, setProblem] = useState<string>();
  const [added, setAdded] = useState<string>();
  const form = useRef<HTMLFormElement>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    const fields = new FormData(event.currentTarget);
    const cents = parseMoney(String(fields.get("amount")));
    if (!cents) {
      setProblem("Enter an amount such as 12.50.");
      return;
    }
    setProblem(undefined);
    const body: Schemas["TransactionInput"] = {
      account_id: String(fields.get("account")),
      posted_on: String(fields.get("day")),
      description: String(fields.get("what")).trim(),
      amount_cents: out ? -cents : cents,
      category: (fields.get("category") || null) as Schemas["TransactionInput"]["category"],
    };
    let saved: Entry | undefined;
    const done = await run(async () => {
      saved = await (entry
        ? api<Entry>(`/transactions/${entry.id}`, "PUT", body)
        : api<Entry>("/transactions", "POST", body));
    });
    if (!done || !saved) return;
    if (submitter?.value !== "another") return close();
    setAdded(`${body.description}, ${money(cents)}, added to ${label(saved.category)}.`);
    const { what, amount, category } = form.current!.elements as unknown as Record<
      string,
      HTMLInputElement
    >;
    what!.value = amount!.value = category!.value = "";
    what!.focus();
  }

  if (accounts?.length === 0) return <NoAccounts close={close} />;
  return (
    <Dialog title={entry ? "Edit entry" : "Add a transaction"} close={close}>
      {accounts && (
        <form ref={form} onSubmit={submit} className="space-y-4">
          <Direction out={out} onChange={setOut} />
          <TextField
            label={out ? "What was it?" : "Where did it come from?"}
            name="what"
            maxLength={60}
            autoComplete="off"
            defaultValue={entry?.description}
            required
            autoFocus
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <MoneyField
              label="Amount"
              name="amount"
              defaultValue={entry && moneyInputValue(Math.abs(entry.amount_cents))}
              error={problem}
              required
            />
            <TextField
              label="Date"
              name="day"
              type="date"
              max={today()}
              defaultValue={entry?.posted_on ?? today()}
              required
            />
            <SelectField label="Account" name="account" defaultValue={entry?.account_id}>
              {accounts.map(({ id, name, kind }) => (
                <option key={id} value={id}>
                  {name}
                  {OWED_KINDS.includes(kind) && " (owed)"}
                </option>
              ))}
            </SelectField>
            <SelectField label="Category" name="category" defaultValue={entry?.category ?? ""}>
              <option value="">Sort it for me</option>
              <CategoryOptions own={own} />
            </SelectField>
          </div>
          <p className="text-sm text-ink-soft">
            When the statement comes in later, the bank’s row takes the place of this one, so
            nothing counts twice.
            {entry &&
              entry.parts.length > 0 &&
              " A new amount or category puts a split purchase back together."}
          </p>
          {added && <SuccessNote>{added}</SuccessNote>}
          {error && <ErrorNote>{error}</ErrorNote>}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" busy={busy}>
              {entry ? "Save changes" : "Add"}
            </Button>
            {!entry && (
              <Button type="submit" look="secondary" value="another" disabled={busy}>
                Add and enter another
              </Button>
            )}
          </div>
        </form>
      )}
    </Dialog>
  );
}
