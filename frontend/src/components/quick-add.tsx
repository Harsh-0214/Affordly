"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { BUILT_IN, useCategories } from "@/lib/categories";
import { money, parseMoney, readable, shortDate, today } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Direction, EntryDialog, NoAccounts } from "./entry-form";
import { rate, Thumbs } from "./sides";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { CategoryIcon, Icon } from "./ui/icon";

type Entry = Schemas["TransactionRead"];
type Change = Partial<Schemas["TransactionInput"]>;

const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", ".", "0"];
const TYPING = /^\d{0,6}(\.\d{0,2})?$/;
const MONEY_IN = ["pay", "income", "transfers"];
const TILES_FIRST = 9;
const CHIP =
  "inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-left font-semibold transition-[background-color,transform] duration-150 ease-glide active:scale-[0.97] disabled:opacity-60";
const PLAIN = "bg-well hover:bg-tint-deep";
const CHOSEN = "bg-action text-on-action";

function dayBefore(day: string, days: number): string {
  return new Date(Date.parse(day) - days * 86_400_000).toISOString().slice(0, 10);
}

/** Moves the focus along with the steps, so a screen reader says where we are. */
function StepTitle({ children }: { children: ReactNode }) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  return (
    <h3 ref={title} tabIndex={-1} className="text-2xl outline-none">
      {children}
    </h3>
  );
}

function Chips({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label}>
      <p aria-hidden className="mb-2 text-sm font-semibold text-ink-soft">
        {label}
      </p>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

function Chip({
  on = false,
  busy,
  onClick,
  children,
}: {
  on?: boolean;
  busy: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      disabled={busy}
      onClick={onClick}
      className={`${CHIP} ${on ? CHOSEN : PLAIN}`}
    >
      {children}
    </button>
  );
}

/** Tap the amount, tap what it was, done. Everything else has a good guess and can be changed. */
export function QuickAdd({ close }: { close: () => void }) {
  const accounts = useApi<Schemas["AccountList"]>("/accounts").data?.accounts;
  const usual = useApi<Schemas["QuickAddRead"]>("/quick-add").data;
  const { own, label } = useCategories();
  const { run, busy, error } = useAction();
  const [step, setStep] = useState<"amount" | "what" | "done">("amount");
  const [out, setOut] = useState(true);
  const [typed, setTyped] = useState("");
  const [name, setName] = useState("");
  const [allTiles, setAllTiles] = useState(false);
  const [saved, setSaved] = useState<Entry>();
  const [account, setAccount] = useState<string>();
  const [inFull, setInFull] = useState(false);

  if (accounts?.length === 0) return <NoAccounts close={close} />;
  if (inFull) return <EntryDialog entry={saved} close={close} />;
  if (!accounts) return null;

  const cents = parseMoney(typed) ?? 0;
  const spendable = accounts.find(({ is_spendable }) => is_spendable) ?? accounts[0]!;
  const from = account ?? usual?.account_id ?? spendable.id;
  const usuals = out ? (usual?.usuals ?? []) : [];
  const spending = BUILT_IN.map(([key]) => key).filter(
    (key) => ![...MONEY_IN, "uncategorized"].includes(key),
  );
  const used = usual?.categories ?? [];
  const tiles = out ? [...new Set([...used, ...own.map(({ key }) => key), ...spending])] : MONEY_IN;
  const shown = allTiles ? tiles : tiles.slice(0, TILES_FIRST);

  const press = (next: string) => TYPING.test(next) && setTyped(next);

  /** One request for a new entry or a change to it. */
  const save = (change: Change) =>
    run(async () => {
      const body = {
        account_id: saved?.account_id ?? from,
        posted_on: saved?.posted_on ?? today(),
        description: saved?.description ?? "",
        amount_cents: saved?.amount_cents ?? 0,
        category: saved?.category ?? null,
        ...change,
      } as Schemas["TransactionInput"];
      const entry = await api<Entry>(
        saved ? `/transactions/${saved.id}` : "/transactions",
        saved ? "PUT" : "POST",
        body,
      );
      setSaved(entry);
      setStep("done");
    });

  const pick = (description: string, category: string | null, amount = cents) =>
    save({
      description,
      category: category as Change["category"],
      amount_cents: out ? -amount : amount,
    });

  function again() {
    setStep("amount");
    setTyped("");
    setName("");
    setSaved(undefined);
  }

  async function takeBack() {
    if (await run(() => api(`/transactions/${saved!.id}`, "DELETE"))) again();
  }

  const problem = error && <ErrorNote>{error}</ErrorNote>;

  if (step === "done" && saved) {
    const now = today();
    const days = [
      { day: now, name: "Today" },
      { day: dayBefore(now, 1), name: "Yesterday" },
      { day: dayBefore(now, 2), name: shortDate(dayBefore(now, 2)) },
    ];
    return (
      <Dialog title="Added" close={close}>
        <div className="grid gap-5">
          <div className="flex items-center gap-4 rounded-md bg-go-pale p-4 text-go">
            <Icon name="check" draw className="size-7" />
            <div className="min-w-0 grow text-ink">
              <StepTitle>
                <span className="figure">{money(Math.abs(saved.amount_cents))}</span>{" "}
                {readable(saved.description)}
              </StepTitle>
              <p className="text-ink-soft">{label(saved.category)}</p>
            </div>
          </div>
          <Chips label="When?">
            {days.map(({ day, name: when }) => (
              <Chip
                key={day}
                on={saved.posted_on === day}
                busy={busy}
                onClick={() => save({ posted_on: day })}
              >
                {when}
              </Chip>
            ))}
            <input
              type="date"
              aria-label="Another day"
              max={now}
              value={saved.posted_on}
              disabled={busy}
              onChange={({ target }) => target.value && save({ posted_on: target.value })}
              className="min-h-11 rounded-full border border-line-strong bg-surface px-4"
            />
          </Chips>
          {accounts.length > 1 && (
            <Chips label={saved.amount_cents < 0 ? "Paid from" : "Into"}>
              {accounts.map(({ id, name: which }) => (
                <Chip
                  key={id}
                  on={saved.account_id === id}
                  busy={busy}
                  onClick={() => {
                    setAccount(id);
                    void save({ account_id: id });
                  }}
                >
                  {which}
                </Chip>
              ))}
            </Chips>
          )}
          {saved.side && (
            <div className="flex items-center justify-between gap-4">
              <p className="font-semibold">Worth it so far?</p>
              <Thumbs
                side={saved.side}
                about={readable(saved.description)}
                busy={busy}
                onRate={(verdict) =>
                  run(async () => {
                    await rate({ ids: [saved.id] }, verdict);
                    setSaved({ ...saved, verdict, side: verdict ?? "open" });
                  })
                }
              />
            </div>
          )}
          {problem}
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={close}>Done</Button>
            <Button look="secondary" onClick={again}>
              Add another
            </Button>
            <Button look="quiet" className="px-2!" busy={busy} onClick={takeBack}>
              Undo
            </Button>
          </div>
        </div>
      </Dialog>
    );
  }

  if (step === "what") {
    const submit = (event: FormEvent) => {
      event.preventDefault();
      if (name.trim()) void pick(name.trim(), null);
    };
    return (
      <Dialog title="Add a transaction" close={close}>
        <div className="grid gap-5">
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label="Back to the amount"
              onClick={() => setStep("amount")}
              className="-ml-3 flex size-11 shrink-0 items-center justify-center rounded-full hover:bg-well"
            >
              <Icon name="left" />
            </button>
            <StepTitle>
              What was the <span className="figure">{money(cents)}</span> {out ? "for?" : "from?"}
            </StepTitle>
          </div>
          {usuals.length > 0 && (
            <Chips label="The usual">
              {usuals.map(({ merchant, category }) => (
                <Chip key={merchant} busy={busy} onClick={() => pick(merchant, category)}>
                  {readable(merchant)}
                </Chip>
              ))}
            </Chips>
          )}
          <div role="group" aria-label="Or pick a kind" className="grid grid-cols-3 gap-2">
            {shown.map((key) => (
              <button
                key={key}
                type="button"
                disabled={busy}
                onClick={() => pick(name.trim() || label(key), key)}
                className="flex min-h-22 flex-col items-center justify-center gap-1.5 rounded-sm bg-canvas px-1.5 py-2.5 text-center text-sm leading-tight font-semibold transition-[background-color,transform] duration-150 ease-glide hover:bg-tint active:scale-[0.97] disabled:opacity-60"
              >
                <CategoryIcon category={key} />
                <span className="max-w-full break-words">{label(key)}</span>
              </button>
            ))}
          </div>
          {tiles.length > shown.length && (
            <Button
              look="quiet"
              className="-my-2 justify-self-start px-0!"
              onClick={() => setAllTiles(true)}
            >
              Show {tiles.length - shown.length} more
            </Button>
          )}
          <form onSubmit={submit} className="flex items-end gap-2">
            <label className="min-w-0 grow">
              <span className="mb-1.5 block text-sm font-semibold text-ink-soft">
                Or type a name and we sort it
              </span>
              <input
                value={name}
                maxLength={60}
                autoComplete="off"
                onChange={({ target }) => setName(target.value)}
                className="min-h-11 w-full rounded-sm border border-line-strong bg-surface px-3.5"
              />
            </label>
            <Button type="submit" look="secondary" busy={busy} disabled={!name.trim()}>
              Add
            </Button>
          </form>
          {problem}
        </div>
      </Dialog>
    );
  }

  return (
    <Dialog title="Add a transaction" close={close}>
      <form
        className="grid gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (cents) setStep("what");
        }}
      >
        <Direction out={out} onChange={setOut} />
        <label className="figure flex items-center justify-center text-6xl font-bold tracking-tight">
          <span className="sr-only">Amount</span>
          <span aria-hidden className={typed ? "" : "text-ink-soft"}>
            $
          </span>
          <input
            // The pad below does the typing on a phone, and a keyboard works everywhere else.
            inputMode="none"
            autoFocus
            autoComplete="off"
            placeholder="0"
            value={typed}
            size={Math.max(typed.length, 1)}
            onChange={({ target }) => press(target.value.replace(/[$,\s]/g, ""))}
            className="max-w-72 min-w-[1ch] bg-transparent caret-accent outline-none [field-sizing:content] placeholder:text-ink-soft"
          />
        </label>
        {!typed && usuals.length > 0 && (
          <Chips label="Same as always? One tap adds it">
            {usuals.slice(0, 4).map(({ merchant, category, amount_cents: price }) => (
              <Chip key={merchant} busy={busy} onClick={() => pick(merchant, category, price)}>
                {readable(merchant)}
                <span className="figure font-normal">{money(price)}</span>
              </Chip>
            ))}
          </Chips>
        )}
        <div role="group" aria-label="Number pad" className="grid grid-cols-3 gap-2">
          {KEYS.map((key) => (
            <button
              key={key}
              type="button"
              aria-label={key === "." ? "Point" : key}
              onClick={() => press(typed + key)}
              className="figure min-h-13 rounded-sm bg-canvas text-2xl font-semibold transition-[background-color,transform] duration-100 hover:bg-tint active:scale-95"
            >
              {key}
            </button>
          ))}
          <button
            type="button"
            aria-label="Erase the last one"
            onClick={() => setTyped(typed.slice(0, -1))}
            className="flex min-h-13 items-center justify-center rounded-sm bg-canvas transition-[background-color,transform] duration-100 hover:bg-tint active:scale-95"
          >
            <Icon name="erase" className="size-6" />
          </button>
        </div>
        {problem}
        <Button type="submit" disabled={!cents}>
          Next
        </Button>
        <p className="flex flex-wrap justify-center gap-x-6 text-sm">
          <Link
            href="/import"
            onClick={close}
            className="inline-flex min-h-9 items-center font-semibold underline underline-offset-4"
          >
            Import files
          </Link>
          <button
            type="button"
            onClick={() => setInFull(true)}
            className="min-h-9 font-semibold underline underline-offset-4"
          >
            Use the full form
          </button>
        </p>
      </form>
    </Dialog>
  );
}
