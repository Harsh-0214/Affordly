"use client";

import { type FormEvent, useState } from "react";
import { type AccountKind, KIND_LABELS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { type Draft, emptyDraft, mergeHoldings, readDrafts } from "@/lib/portfolio/draft";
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
  { key: "value", label: "Worth now ($)", extra: { inputMode: "decimal" } },
  { key: "cost", label: "You paid ($)", extra: { inputMode: "decimal" } },
] as const;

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
  const what = draft.symbol || `row ${place + 1}`;
  return (
    <li className="group grid grid-cols-6 items-end gap-2 border-t border-line py-3 first:border-0 sm:grid-cols-[6rem_1fr_6rem_8rem_8rem_2.75rem]">
      {COLUMNS.map(({ key, label, extra }) => (
        <label
          key={key}
          className={`text-sm sm:col-span-1 ${key === "symbol" ? "col-span-2" : key === "name" ? "col-span-4" : "col-span-2"}`}
        >
          <span className="mb-1 block text-ink-soft sm:sr-only sm:group-first:not-sr-only sm:group-first:mb-1">
            {label}
          </span>
          <input
            {...extra}
            value={draft[key]}
            autoComplete="off"
            onChange={(event) => onChange({ ...draft, [key]: event.target.value })}
            className={`min-h-11 w-full rounded-sm border border-line-strong bg-surface px-2 text-base sm:px-3 ${
              key === "symbol" ? "font-bold uppercase" : key === "name" ? "" : "figure text-right"
            }`}
          />
        </label>
      ))}
      <button
        type="button"
        aria-label={`Remove ${what}`}
        onClick={onRemove}
        className="col-span-6 flex min-h-11 items-center justify-center rounded-sm text-ink-soft hover:bg-canvas hover:text-ink sm:col-span-1"
      >
        <Icon name="cross" />
      </button>
    </li>
  );
}

/** The holdings of one account, open for changes. Nothing is kept until Save is pressed. */
export function HoldingsEditor({
  accounts,
  account,
  startWith,
  isPart = false,
  onSaved,
  close,
}: {
  accounts: Account[];
  /** Set when changing an account that is already here. */
  account?: Account;
  startWith: Draft[];
  /** A picture may show only some of the holdings. */
  isPart?: boolean;
  onSaved: (accountName: string, count: number) => void;
  close: () => void;
}) {
  const { run, busy, error } = useAction();
  const [drafts, setDrafts] = useState(startWith.length > 0 ? startWith : [emptyDraft()]);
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

  async function submit(event: FormEvent) {
    event.preventDefault();
    const read = readDrafts(drafts);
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
    if (await run(() => api("/investments", "PUT", body))) {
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
      {(problem ?? error) && <ErrorNote>{problem ?? error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          Save holdings
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
