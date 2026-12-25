"use client";

import { type FormEvent, useState } from "react";
import { PAYMENT_LABELS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { MoneyField, SelectField, TextField } from "../ui/field";

export function PaymentForm({
  payment,
  close,
  remove,
}: {
  payment?: Schemas["PaymentRead"];
  close: () => void;
  remove?: () => void;
}) {
  const { run, busy, error } = useAction();
  const [problem, setProblem] = useState<string>();
  const nextDate = payment?.next_date ?? payment?.first_date;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = parseMoney(String(form.get("amount")));
    if (!amount) {
      setProblem("Enter an amount such as 500 or 49.99.");
      return;
    }
    setProblem(undefined);
    const date = String(form.get("date"));
    const body: Schemas["PaymentInput"] = {
      name: String(form.get("name")),
      amount_cents: amount,
      frequency: String(form.get("frequency")) as Schemas["PaymentFrequency"],
      // Keep the first date if it did not change, so a bill on the 31st stays on the 31st.
      first_date: payment && date === nextDate ? payment.first_date : date,
    };
    const change = () =>
      payment ? api(`/payments/${payment.id}`, "PUT", body) : api("/payments", "POST", body);
    if (await run(change)) close();
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="grid items-end gap-5 sm:grid-cols-2">
        <TextField
          label="What is it for?"
          name="name"
          maxLength={60}
          placeholder="Life insurance"
          autoComplete="off"
          defaultValue={payment?.name}
          required
          autoFocus
        />
        <MoneyField
          label="How much each time?"
          name="amount"
          defaultValue={moneyInputValue(payment?.amount_cents)}
          error={problem}
          required
        />
        <SelectField
          label="How often?"
          name="frequency"
          defaultValue={payment?.frequency ?? "yearly"}
        >
          {Object.entries(PAYMENT_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField
          label="When is the next one?"
          name="date"
          type="date"
          min="2000-01-01"
          max="2100-01-01"
          defaultValue={nextDate}
          required
        />
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          {payment ? "Save changes" : "Add payment"}
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
        {payment && remove && (
          <Button
            look="quiet"
            className="text-stop! sm:ml-auto"
            aria-label={`Remove ${payment.name}`}
            onClick={remove}
          >
            Remove
          </Button>
        )}
      </div>
    </form>
  );
}
