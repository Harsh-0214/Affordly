"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote, SuccessNote } from "../ui/feedback";
import { MoneyField } from "../ui/field";

/** Every balance we are missing, in one go. Any of them can stay empty. */
export function QuickBalances({ accounts }: { accounts: Schemas["AccountRead"][] }) {
  const { run, busy, error } = useAction();
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const missing = accounts.filter(({ balance_cents }) => balance_cents === null);

  if (missing.length === 0) {
    return done && <SuccessNote>Balances saved. Now we can see the whole picture.</SuccessNote>;
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const typed = missing.flatMap((account) => {
      const text = String(form.get(account.id)).trim();
      return text ? [{ account, cents: parseMoney(text) }] : [];
    });
    const wrong = typed.filter(({ cents }) => cents === null);
    setProblems(
      typed.length === 0
        ? { [missing[0]!.id]: "Enter at least one balance, such as 1,250 or 0." }
        : Object.fromEntries(
            wrong.map(({ account }) => [account.id, "Enter an amount such as 1,250 or 0."]),
          ),
    );
    if (typed.length === 0 || wrong.length > 0) return;
    const saved = await run(async () => {
      for (const { account, cents } of typed) {
        const body: Schemas["AccountInput"] = {
          name: account.name,
          kind: account.kind,
          balance_cents: cents!,
          is_spendable: account.is_spendable,
        };
        await api(`/accounts/${account.id}`, "PUT", body);
      }
    });
    if (saved) setDone(true);
  }

  return (
    <section
      aria-labelledby="quick-balances"
      className="animate-rise rounded-md bg-tint p-5 sm:px-7 sm:py-6"
    >
      <h2 id="quick-balances" className="card-title">
        How much is in each one today?
      </h2>
      <p className="mt-1 max-w-prose">
        Statements show what moved, not what you have. Peek at your bank app, type the numbers here
        and you&rsquo;re set.
      </p>
      <form onSubmit={save} noValidate className="mt-4 space-y-4">
        <div className="grid items-end gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {missing.map((account) => (
            <MoneyField
              key={account.id}
              label={account.is_owed ? `${account.name}, what you owe` : account.name}
              name={account.id}
              error={problems[account.id]}
            />
          ))}
        </div>
        {error && <ErrorNote>{error}</ErrorNote>}
        <Button type="submit" busy={busy}>
          Save {missing.length === 1 ? "balance" : "balances"}
        </Button>
      </form>
    </section>
  );
}
