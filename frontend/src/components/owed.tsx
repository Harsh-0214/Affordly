"use client";

import { api, type Schemas } from "@/lib/api";
import { money, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";

type Owed = Schemas["OwedRead"];

function OwedRow({ debt, onPaid }: { debt: Owed; onPaid: (text: string) => void }) {
  const { run, busy, error } = useAction();
  const { deposit } = debt;
  const paid = async (deposit_id?: string) => {
    const done = await run(() =>
      api(`/owed/${debt.id}`, "PUT", { is_paid_back: true, deposit_id: deposit_id ?? null }),
    );
    if (done) onPaid(`You and ${debt.owed_by} are square. Good friends pay back!`);
  };
  const about = `${debt.owed_by}, ${readable(debt.description)}`;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
      <div className="min-w-0">
        <p className="font-semibold break-words">
          {debt.owed_by} <span className="figure">{money(debt.amount_cents)}</span>
        </p>
        <p className="text-sm text-ink-soft">
          {readable(debt.description)}, {shortDate(debt.posted_on)}
          {deposit && (
            <span className="block text-ink">
              Is this it? {readable(deposit.description)}, {shortDate(deposit.posted_on)}
            </span>
          )}
        </p>
        {error && <ErrorNote>{error}</ErrorNote>}
      </div>
      <div className="flex flex-wrap gap-2">
        {deposit && (
          <Button
            className="px-4!"
            busy={busy}
            aria-label={`Yes, that's it: ${about}`}
            onClick={() => paid(deposit.id)}
          >
            Yes, that&apos;s it
          </Button>
        )}
        <Button
          look="secondary"
          className="px-4!"
          disabled={busy}
          aria-label={`${deposit ? "Paid another way" : "Paid back"}: ${about}`}
          onClick={() => paid()}
        >
          {deposit ? "Paid another way" : "Paid back"}
        </Button>
      </div>
    </li>
  );
}

/** Who still has to pay their part. Nothing to see when everyone is square. */
export function OwedPanel({ onPaid }: { onPaid: (text: string) => void }) {
  const { data } = useApi<Schemas["OwedList"]>("/owed");
  if (!data?.items.length) return null;
  return (
    <section
      id="owed"
      aria-labelledby="owed-title"
      className="mb-6 scroll-mt-20 animate-rise rounded-md bg-surface px-5 pt-5 pb-1 sm:px-7"
    >
      <h2 id="owed-title" className="card-title">
        Friends owe you <span className="figure">{money(data.total_cents)}</span>
      </h2>
      <p className="mt-1 text-sm text-ink-soft">
        None of this counts as your spending. Check it off once the money is back.
      </p>
      <ul className="mt-1 divide-y divide-line">
        {data.items.map((debt) => (
          <OwedRow key={debt.id} debt={debt} onPaid={onPaid} />
        ))}
      </ul>
    </section>
  );
}
