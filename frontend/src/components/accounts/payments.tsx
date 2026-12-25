"use client";

import { useState } from "react";
import { PAYMENT_LABELS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { longDate, money, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { Confirm } from "../ui/confirm";
import { LoadFailed, Loading } from "../ui/feedback";
import { Panel } from "../ui/page";
import { PaymentForm } from "./payment-form";
import { Row } from "./row";

type Payment = Schemas["PaymentRead"];

function plan(payment: Payment): string | null {
  if (payment.next_date === null) return "This has passed, so it no longer counts.";
  if (payment.in_statements) return "Also in your statements, so we count it once.";
  if (payment.set_aside_cents > 0) {
    return `Keep ${money(payment.set_aside_cents)} ready for it now.`;
  }
  return null;
}

function DateTile({ date }: { date: string | null }) {
  const [month, day] = date ? shortDate(date).split(" ") : ["Done", ""];
  return (
    <span
      aria-hidden
      className="flex size-13 shrink-0 flex-col items-center justify-center rounded-sm bg-mint leading-tight"
    >
      <span className="text-xs">{month}</span>
      {day && <span className="figure text-xl font-bold">{day}</span>}
    </span>
  );
}

function PaymentRow({ payment }: { payment: Payment }) {
  const note = plan(payment);
  return (
    <Row
      name={payment.name}
      amount={<span className="figure font-bold">{money(payment.amount_cents)}</span>}
      lead={<DateTile date={payment.next_date} />}
      detail={
        <>
          <p>
            {PAYMENT_LABELS[payment.frequency]}
            {payment.next_date && `, next on ${longDate(payment.next_date)}`}
          </p>
          {note && <p>{note}</p>}
        </>
      }
      editForm={(close, remove) => <PaymentForm payment={payment} close={close} remove={remove} />}
      confirm={(close) => (
        <Confirm
          title={`Remove ${payment.name}`}
          confirmLabel="Remove payment"
          action={() => api(`/payments/${payment.id}`, "DELETE")}
          close={close}
        >
          Remove this payment? We will stop planning for it.
        </Confirm>
      )}
    />
  );
}

export function Payments() {
  const { data, error, mutate } = useApi<Schemas["PaymentList"]>("/payments");
  const [adding, setAdding] = useState(false);
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your payments" />;
  return (
    <Panel title="Scheduled payments">
      <p className="text-ink-soft">
        Bills you know are coming, like life insurance every January. We hold money back for them
        before we say you can afford something.
      </p>
      {data.payments.length > 0 && (
        <ul className="mt-2 divide-y divide-line">
          {data.payments.map((payment) => (
            <PaymentRow key={payment.id} payment={payment} />
          ))}
        </ul>
      )}
      {data.monthly_total_cents > 0 && (
        <p className="border-t-2 border-ink pt-3">
          Set aside <strong className="figure">{money(data.monthly_total_cents)}</strong> a month
          and these are covered.
        </p>
      )}
      <div className="mt-5">
        {adding ? (
          <PaymentForm close={() => setAdding(false)} />
        ) : (
          <Button look="secondary" onClick={() => setAdding(true)}>
            Add a payment
          </Button>
        )}
      </div>
    </Panel>
  );
}
