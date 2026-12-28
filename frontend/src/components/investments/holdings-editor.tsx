"use client";

import { type FormEvent, useState } from "react";
import { money, moneyInputValue } from "@/lib/format";
import { type AccountKind, KIND_LABELS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import { type Draft, emptyDraft, mergeHoldings, readDrafts, worthAt } from "@/lib/portfolio/draft";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { CheckField, SelectField, TextField } from "../ui/field";
import { Icon } from "../ui/icon";

type Account = Schemas["InvestmentAccount"];

const KINDS: AccountKind[] = ["tfsa", "fhsa", "rrsp", "investment"];
const NEW = "new";

const COLUMNS = [
  { key: "symbol", label: "Symbol", extra: { maxLength: 16, autoCapitalize: "characters" } },
  { key: "name", label: "Name", extra: { maxLength: 60 } },
  { key: "quantity", label: "Shares", extra: { inputMode: "decimal" } },
  { key: "currency", label: "Currency", extra: {} },
  { key: "value", label: "Worth now ($)", extra: { inputMode: "decimal" } },
  { key: "cost", label: "You paid ($)", extra: { inputMode: "decimal" } },
] as const;

const SPANS: Record<(typeof COLUMNS)[number]["key"], string> = {
  symbol: "col-span-2",
  name: "col-span-4",
  quantity: "col-span-3",
  currency: "col-span-3",
  value: "col-span-3",
  cost: "col-span-3",
};
const BOX =
  "min-h-11 w-full rounded-sm border border-line-strong bg-surface px-2 text-base sm:px-3";

/** Which market a listing is on, for when the same letters are two companies. */
const place = (listing: string) => (/\.(TO|V|NE)$/.test(listing) ? "in Canada" : "in the US");

/** One tap instead of looking the price up. */
function PriceOffer({ draft, onUse }: { draft: Draft; onUse: (value: string) => void }) {
  const symbol = draft.symbol.trim().toUpperCase();
  const canAsk = /^[A-Z0-9.-]{1,16}$/.test(symbol) && symbol !== "CASH";
  const { data } = useApi<Schemas["PriceChoices"]>(canAsk ? `/investments/prices/${symbol}` : null);
  const offers = (data?.choices ?? []).flatMap(({ listing, price_cents: each }) => {
    const cents = worthAt(draft.quantity, each);
    return cents ? [{ listing, each, cents }] : [];
  });
  if (offers.length === 0) return null;
  return (
    <div className="col-span-full flex flex-wrap items-center gap-x-4 text-sm">
      {offers.map(({ listing, each, cents }) => (
        <Button
          key={listing}
          look="quiet"
          className="px-0! text-left text-sm!"
          onClick={() => onUse(moneyInputValue(cents))}
        >
          Use {money(cents)}, at {money(each)} a share{offers.length > 1 && ` ${place(listing)}`}
        </Button>
      ))}
    </div>
  );
}

function DraftRow({
  draft,
  place,
  onChange,
  onRemove,
}: {
  draft: Draft;
  place: number;
  onChange: (draft: Draft) => void;
  onRemove: () => void;
}) {
  const [settled, setSettled] = useState(false);
  const what = draft.symbol || `row ${place + 1}`;
  return (
    <li className="group grid grid-cols-6 items-end gap-2 border-t border-line py-3 first:border-0 md:grid-cols-[5.5rem_1fr_6rem_5.5rem_7rem_7rem_2.75rem]">
      {COLUMNS.map(({ key, label, extra }) => (
        <label key={key} className={`text-sm md:col-span-1 ${SPANS[key]}`}>
          <span className="mb-1 block text-ink-soft md:sr-only md:group-first:not-sr-only md:group-first:mb-1">
            {label}
          </span>
          {key === "currency" ? (
            <select
              value={draft.currency}
              onChange={(event) =>
                onChange({ ...draft, currency: event.target.value as Draft["currency"] })
              }
              className={BOX}
            >
              {!draft.currency && <option value="">Pick</option>}
              <option>CAD</option>
              <option>USD</option>
            </select>
          ) : (
            <input
              {...extra}
              value={draft[key]}
              autoComplete="off"
              onFocus={() => setSettled(key !== "symbol")}
              onBlur={() => setSettled(true)}
              onChange={(event) => onChange({ ...draft, [key]: event.target.value })}
              className={`${BOX} ${
                key === "symbol" ? "font-bold uppercase" : key === "name" ? "" : "figure text-right"
              }`}
            />
          )}
        </label>
      ))}
      <button
        type="button"
        aria-label={`Remove ${what}`}
        onClick={onRemove}
        className="order-last col-span-6 flex min-h-11 items-center justify-center rounded-sm text-ink-soft hover:bg-canvas hover:text-ink md:order-none md:col-span-1"
      >
        <Icon name="cross" />
      </button>
      {settled && !draft.value.trim() && (
        <PriceOffer
          draft={draft}
          onUse={(value) => onChange({ ...draft, value, currency: "CAD" })}
        />
      )}
    </li>
  );
}

/** The holdings of one account, open for changes. Nothing is kept until Save is pressed. */
export function HoldingsEditor({
  accounts,
  account,
  startWith,
  usdRate,
  isPart = false,
  onSaved,
  close,
}: {
  accounts: Account[];
  /** Set when changing an account that is already here. */
  account?: Account;
  startWith: Draft[];
  /** Canadian dollars for one US dollar, if the picture gave it away. */
  usdRate?: number | null;
  /** A picture may show only some of the holdings. */
  isPart?: boolean;
  onSaved: (accountName: string, count: number) => void;
  close: () => void;
}) {
  const { run, busy, error } = useAction();
  const [drafts, setDrafts] = useState(startWith.length > 0 ? startWith : [emptyDraft()]);
  const [typedRate, setTypedRate] = useState(usdRate ? String(usdRate) : "");
  const [target, setTarget] = useState(account?.id ?? accounts[0]?.id ?? NEW);
  const [name, setName] = useState("TFSA");
  const [kind, setKind] = useState<AccountKind>("tfsa");
  const [keepOthers, setKeepOthers] = useState(true);
  const [problem, setProblem] = useState<string>();

  const chosen = accounts.find(({ id }) => id === target);
  const symbols = drafts.map(({ symbol }) => symbol.trim().toUpperCase());
  const others = isPart
    ? (chosen?.holdings.filter(({ symbol }) => !symbols.includes(symbol)) ?? [])
    : [];
  const hasUsd = drafts.some(({ currency }) => currency === "USD");
  // The person only has to fill in the rate when we cannot find it ourselves.
  const today = useApi<Schemas["UsdRate"]>(hasUsd ? "/investments/usd-rate" : null);
  const asks = Boolean(today.error) || today.data?.rate === null;
  const rate = today.data?.rate ? String(today.data.rate) : typedRate;
  const soFar = readDrafts(drafts, rate);
  const total =
    "holdings" in soFar
      ? soFar.holdings.reduce((sum, { value_cents: cents }) => sum + cents, 0)
      : 0;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const read = readDrafts(drafts, rate);
    if ("problem" in read) return setProblem(read.problem);
    if (read.holdings.length === 0 && !account) {
      return setProblem("Add at least one holding first.");
    }
    setProblem(undefined);
    const holdings = isPart
      ? mergeHoldings(read.holdings, chosen?.holdings ?? [], keepOthers)
      : read.holdings;
    const body: Schemas["HoldingsInput"] = {
      account_name: chosen?.name ?? name.trim(),
      account_kind: chosen?.kind ?? kind,
      holdings,
    };
    const save = async () => {
      await api("/investments", "PUT", body);
      // Prices are looked up right away. When that fails, what was typed in still stands.
      await api("/investments/prices", "POST").catch(() => undefined);
    };
    if (await run(save)) {
      onSaved(body.account_name, read.holdings.length);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      {!account && (
        <div className="grid max-w-2xl gap-4 sm:grid-cols-2">
          {accounts.length > 0 && (
            <SelectField
              label="Which account is this?"
              value={target}
              onChange={(event) => setTarget(event.target.value)}
            >
              {accounts.map(({ id, name: known }) => (
                <option key={id} value={id}>
                  {known}
                </option>
              ))}
              <option value={NEW}>A new account</option>
            </SelectField>
          )}
          {target === NEW && (
            <>
              <SelectField
                label="Type"
                value={kind}
                onChange={(event) => {
                  const next = event.target.value as AccountKind;
                  if (name === KIND_LABELS[kind]) setName(KIND_LABELS[next]);
                  setKind(next);
                }}
              >
                {KINDS.map((value) => (
                  <option key={value} value={value}>
                    {KIND_LABELS[value]}
                  </option>
                ))}
              </SelectField>
              <TextField
                label="Account name"
                value={name}
                maxLength={60}
                required
                autoComplete="off"
                onChange={(event) => setName(event.target.value)}
              />
            </>
          )}
        </div>
      )}
      <ul>
        {drafts.map((draft, place) => (
          <DraftRow
            key={draft.key}
            draft={draft}
            place={place}
            onChange={(next) =>
              setDrafts((all) => all.map((other) => (other.key === next.key ? next : other)))
            }
            onRemove={() => setDrafts((all) => all.filter(({ key }) => key !== draft.key))}
          />
        ))}
      </ul>
      <Button
        look="quiet"
        className="-ml-3 px-3!"
        onClick={() => setDrafts((all) => [...all, emptyDraft()])}
      >
        <Icon name="plus" />
        Add a row
      </Button>
      {others.length > 0 && (
        <CheckField
          label={`Also keep ${others.map(({ symbol }) => symbol).join(", ")}`}
          hint="Already in this account, but not in this list. Untick it if you sold them."
          checked={keepOthers}
          onChange={(event) => setKeepOthers(event.target.checked)}
        />
      )}
      {hasUsd && asks && (
        <div className="max-w-md">
          <TextField
            label="One US dollar in Canadian dollars"
            hint={
              usdRate
                ? "We couldn't look up today's rate, so this one comes from your picture. Change it if it looks off."
                : "Such as 1.37. We couldn't look up today's rate just now, so we need your help."
            }
            value={typedRate}
            inputMode="decimal"
            autoComplete="off"
            onChange={(event) => setTypedRate(event.target.value)}
          />
        </div>
      )}
      {hasUsd && total > 0 && (
        <p>
          That adds up to <strong className="figure">{money(total)}</strong> in Canadian dollars
          {!asks && rate && `, at today's rate of ${rate}`}. We save the US ones in Canadian
          dollars, so your totals make sense.
        </p>
      )}
      {(problem ?? error) && <ErrorNote>{problem ?? error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy || (hasUsd && today.isLoading)}>
          Save holdings
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
