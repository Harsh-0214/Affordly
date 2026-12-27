"use client";

import { type FormEvent, useState } from "react";
import { type AccountKind, KIND_LABELS, OWED_KINDS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { CheckField, MoneyField, SelectField, TextField } from "../ui/field";

export function AccountForm({
  account,
  kinds = Object.keys(KIND_LABELS) as AccountKind[],
  close,
  remove,
}: {
  account?: Schemas["AccountRead"];
  /** The types to offer, when the person has already said which sort of money it is. */
  kinds?: AccountKind[];
  close: () => void;
  remove?: () => void;
}) {
  const { run, busy, error } = useAction();
  const [kind, setKind] = useState<AccountKind>(account?.kind ?? kinds[0]!);
  const [spendable, setSpendable] = useState(account?.is_spendable ?? kind === "chequing");
  const [problem, setProblem] = useState<string>();
  const owed = OWED_KINDS.includes(kind);

  function changeKind(next: AccountKind) {
    setKind(next);
    setSpendable(next === "chequing");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const balance = parseMoney(String(form.get("balance")));
    if (balance === null) {
      setProblem("Enter an amount such as 1,250 or 0.");
      return;
    }
    setProblem(undefined);
    const body: Schemas["AccountInput"] = {
      name: String(form.get("name")),
      kind,
      balance_cents: balance,
      is_spendable: spendable && !owed,
    };
    const change = () =>
      account ? api(`/accounts/${account.id}`, "PUT", body) : api("/accounts", "POST", body);
    if (await run(change)) close();
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="grid items-end gap-5 sm:grid-cols-2">
        {kinds.length > 1 && (
          <SelectField
            label="Type of account"
            value={kind}
            onChange={(event) => changeKind(event.target.value as AccountKind)}
            autoFocus
          >
            {kinds.map((value) => (
              <option key={value} value={value}>
                {KIND_LABELS[value]}
              </option>
            ))}
          </SelectField>
        )}
        <TextField
          label="Name"
          name="name"
          maxLength={60}
          placeholder={owed ? "Visa card" : "Everyday account"}
          autoComplete="off"
          defaultValue={account?.name}
          required
          autoFocus={kinds.length === 1}
        />
        <MoneyField
          label={owed ? "How much do you owe?" : "How much is in it?"}
          name="balance"
          defaultValue={moneyInputValue(account?.balance_cents)}
          error={problem}
          required
        />
      </div>
      {!owed && (
        <CheckField
          label="I spend from this account"
          hint="Tick this to count it when you ask “Can I afford this?” Leave savings unticked to keep them safe."
          checked={spendable}
          onChange={(event) => setSpendable(event.target.checked)}
        />
      )}
      {account && owed !== account.is_owed && (
        <p role="status" className="text-sm text-ink-soft">
          This starts the balance history fresh.
        </p>
      )}
      {kind === "credit_card" && (
        <p className="text-sm text-ink-soft">
          Enter the full amount owing as a plain number, with no minus sign. We take it off what you
          have to spend.
        </p>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          {account ? "Save changes" : "Add account"}
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
        {account && remove && (
          <Button
            look="quiet"
            className="text-stop! sm:ml-auto"
            aria-label={`Remove ${account.name}`}
            onClick={remove}
          >
            Remove
          </Button>
        )}
      </div>
    </form>
  );
}
