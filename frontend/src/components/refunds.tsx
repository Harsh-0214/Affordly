"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { money, moneyInputValue, parseMoney, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { MoneyField } from "./ui/field";

type Refund = Schemas["RefundRead"];

/** Something went back to the shop. From here on we watch for the money. */
export function RefundDialog({
  item,
  onSaved,
  close,
}: {
  item: Schemas["TransactionRead"];
  onSaved: (text: string) => void;
  close: () => void;
}) {
  const { run, busy, error } = useAction();
  const [problem, setProblem] = useState<string>();
  const name = readable(item.description);
  const paid = -item.amount_cents;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cents = parseMoney(String(new FormData(event.currentTarget).get("amount")));
    if (!cents || cents > paid) {
      setProblem(`Enter an amount up to ${money(paid)}.`);
      return;
    }
    setProblem(undefined);
    if (await run(() => api(`/refunds/${item.id}`, "PUT", { amount_cents: cents }))) {
      onSaved(`Got it. We'll watch for ${money(cents)} from ${name}.`);
      close();
    }
  }

  return (
    <Dialog
      title="You returned it?"
      about={`${name}, ${money(paid)} on ${shortDate(item.posted_on)}. We'll keep an eye out for the money and remind you if the shop forgets.`}
      close={close}
    >
      <form onSubmit={submit} className="space-y-5">
        <MoneyField
          label="How much should come back?"
          name="amount"
          defaultValue={moneyInputValue(item.refund?.amount_cents ?? paid)}
          error={problem}
          required
        />
        {error && <ErrorNote>{error}</ErrorNote>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" busy={busy}>
            Watch for it
          </Button>
          {item.refund && (
            <Button
              look="quiet"
              disabled={busy}
              onClick={async () => {
                if (await run(() => api(`/refunds/${item.id}`, "DELETE"))) {
                  onSaved(`We stopped watching for ${name}.`);
                  close();
                }
              }}
            >
              I kept it after all
            </Button>
          )}
        </div>
      </form>
    </Dialog>
  );
}

function RefundRow({ refund, onBack }: { refund: Refund; onBack: (text: string) => void }) {
  const { run, busy, error } = useAction();
  const { deposit } = refund;
  const name = readable(refund.description);
  const back = async (deposit_id: string | null) => {
    if (await run(() => api(`/refunds/${refund.transaction_id}/back`, "POST", { deposit_id })))
      onBack(`${money(refund.amount_cents)} back from ${name}. Like it never happened.`);
  };
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
      <div className="min-w-0">
        <p className="font-semibold break-words">
          {name} <span className="figure">{money(refund.amount_cents)}</span>
        </p>
        <p className="text-sm text-ink-soft">
          Bought {shortDate(refund.posted_on)}.{" "}
          {deposit ? (
            <span className="block text-ink">
              Is this it? {readable(deposit.description)}, {shortDate(deposit.posted_on)}
            </span>
          ) : refund.is_late ? (
            <strong className="text-wait">
              {plural(refund.days, "day")} and counting. Time to give them a nudge.
            </strong>
          ) : (
            "Most shops take a week or two."
          )}
        </p>
        {error && <ErrorNote>{error}</ErrorNote>}
      </div>
      <div className="flex flex-wrap gap-2">
        {deposit && (
          <Button
            className="px-4!"
            busy={busy}
            aria-label={`Yes, that's it: ${name}`}
            onClick={() => back(deposit.id)}
          >
            Yes, that&apos;s it
          </Button>
        )}
        <Button
          look="secondary"
          className="px-4!"
          disabled={busy}
          aria-label={`${deposit ? "Came back another way" : "It's back"}: ${name}`}
          onClick={() => back(null)}
        >
          {deposit ? "Came back another way" : "It's back"}
        </Button>
      </div>
    </li>
  );
}

/** Money that shops still owe. Nothing to see when it is all back. */
export function RefundsPanel({ onBack }: { onBack: (text: string) => void }) {
  const { data } = useApi<Schemas["RefundList"]>("/refunds");
  if (!data?.items.length) return null;
  return (
    <section
      id="refunds"
      aria-labelledby="refunds-title"
      className="mb-6 scroll-mt-20 animate-rise rounded-md bg-surface px-5 pt-5 pb-1 sm:px-7"
    >
      <h2 id="refunds-title" className="card-title">
        Refunds on the way <span className="figure">{money(data.total_cents)}</span>
      </h2>
      <ul className="mt-1 divide-y divide-line">
        {data.items.map((refund) => (
          <RefundRow key={refund.transaction_id} refund={refund} onBack={onBack} />
        ))}
      </ul>
    </section>
  );
}
