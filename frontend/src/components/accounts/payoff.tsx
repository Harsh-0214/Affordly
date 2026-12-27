"use client";

import { type FormEvent, useState } from "react";
import type { Schemas } from "@/lib/api";
import {
  money,
  moneyInputValue,
  monthAndYear,
  parseMoney,
  parseRate,
  plural,
  rate,
  today,
} from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { LoadFailed, Loading } from "../ui/feedback";
import { MoneyField, TextField } from "../ui/field";
import { Panel } from "../ui/page";

/** "1 year and 3 months" is easier to picture than "15 months". */
function span(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  if (years === 0) return plural(months, "month");
  return rest === 0
    ? plural(years, "year")
    : `${plural(years, "year")} and ${plural(rest, "month")}`;
}

function monthFromNow(months: number): string {
  const [year = 0, month = 1] = today().split("-").map(Number);
  const place = year * 12 + month - 1 + months;
  return monthAndYear(`${Math.floor(place / 12)}-${String((place % 12) + 1).padStart(2, "0")}`);
}

function Answer({ data }: { data: Schemas["PayoffRead"] }) {
  const { plan, faster, monthly_cents: monthly } = data;
  const extra = money(data.extra_cents, { round: true });
  if (!plan) {
    return (
      <p className="max-w-prose text-lg">
        Interest alone is about{" "}
        <strong className="figure">{money(data.month_interest_cents)}</strong> a month right now, so{" "}
        {money(monthly)} would not clear it. Try a bit more. If that is hard at the moment, call
        your bank and ask for a lower rate. They hear it every day.
      </p>
    );
  }
  const sooner = faster ? plan.months - faster.months : 0;
  const saved = faster ? plan.interest_cents - faster.interest_cents : 0;
  return (
    <div className="max-w-prose space-y-3">
      <p>
        <span className="block font-semibold">Paid off in</span>
        <span className="display figure block text-4xl sm:text-5xl">{span(plan.months)}</span>
      </p>
      <p>
        That is {monthFromNow(plan.months)}, with{" "}
        <strong className="figure">{money(plan.interest_cents, { round: true })}</strong> of
        interest along the way.
      </p>
      {(sooner > 0 || saved >= 100) && (
        <p className="rounded-sm bg-tint px-4 py-3">
          Add {extra} a month and{" "}
          {sooner > 0 && (
            <>
              it is gone <strong>{span(sooner)} sooner</strong>
            </>
          )}
          {sooner > 0 && saved >= 100 && ", and "}
          {saved >= 100 && (
            <>
              you keep <strong className="figure">{money(saved, { round: true })}</strong> that the
              bank was counting on
            </>
          )}
          .
        </p>
      )}
    </div>
  );
}

/** How long a card takes to clear, and what a little more each month would do. */
export function Payoff({ account }: { account: Schemas["AccountDetailRead"] }) {
  const [asked, setAsked] = useState("");
  const [problems, setProblems] = useState<{ monthly?: string; rate?: string }>({});
  const { data, error, mutate } = useApi<Schemas["PayoffRead"]>(
    `/accounts/${account.id}/payoff${asked}`,
  );

  function work(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const monthly = parseMoney(String(form.get("monthly")));
    const bps = parseRate(String(form.get("rate")));
    setProblems({
      monthly: monthly ? undefined : "Enter an amount such as 200.",
      rate: bps === null ? "Enter a rate such as 20.99." : undefined,
    });
    if (monthly && bps !== null) setAsked(`?monthly_cents=${monthly}&rate_bps=${bps}`);
  }

  return (
    <Panel title="Paying it off">
      {error ? (
        <LoadFailed error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading what="your plan" />
      ) : (
        <div className="grid items-start gap-x-10 gap-y-6 lg:grid-cols-2">
          <form onSubmit={work} noValidate className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <MoneyField
                label="You pay each month"
                name="monthly"
                defaultValue={moneyInputValue(data.monthly_cents)}
                error={problems.monthly}
              />
              <TextField
                label="Interest rate a year"
                name="rate"
                inputMode="decimal"
                autoComplete="off"
                defaultValue={rate(data.rate_bps)}
                error={problems.rate}
              />
            </div>
            <Button type="submit" look="secondary">
              Work it out
            </Button>
            <p className="max-w-prose text-sm text-ink-soft">
              This counts what you owe now, {money(data.owed_cents)}, and nothing new on the card.
              We start with a common card rate. Yours is on your statement.
            </p>
          </form>
          <div aria-live="polite">
            <Answer data={data} />
          </div>
        </div>
      )}
    </Panel>
  );
}
