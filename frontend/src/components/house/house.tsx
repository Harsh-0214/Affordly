"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { money, monthAndYear, rate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { AiExplanation } from "../ai-explanation";
import { Explanation } from "../explanation";
import { Button } from "../ui/button";
import { LoadFailed, Loading } from "../ui/feedback";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { ProgressBar } from "../ui/progress";
import { HouseForm } from "./house-form";
import { LearnLink } from "../learn/learn-link";
import { HouseRules } from "./house-rules";

type Plan = Schemas["HousePlanFields"];
type Result = Schemas["HouseResultRead"];
type Lever = Schemas["LeverRead"];

const about = (cents: number) => money(cents, { round: true });

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div
      className={`flex justify-between gap-4 py-1.5 ${strong ? "border-t-2 border-ink font-bold" : ""}`}
    >
      <dt>{label}</dt>
      <dd className="figure shrink-0">{value}</dd>
    </div>
  );
}

function leverText({ kind, amount_cents, ready_on }: Lever): string {
  const amount = about(amount_cents ?? 0);
  const date = ready_on ? monthAndYear(ready_on) : "";
  switch (kind) {
    case "keep_saving":
      return `Keep setting aside ${amount} a month. You get there in ${date}.`;
    case "save_more":
      return `Set aside ${amount} a month to get there by ${date}.`;
    case "lower_price":
      return `Look at homes up to ${amount}.`;
    case "bigger_down_payment":
      return `Put ${amount} down, so the loan is smaller.`;
    case "less_debt":
      return `Lower your monthly debt payments by ${amount}.`;
    case "longer_loan":
      return "Spread the loan over 30 years. Payments drop, but you pay more interest overall.";
  }
}

function Levers({ levers }: { levers: Lever[] }) {
  if (levers.length === 0) return null;
  return (
    <div className="mt-5 border-t border-line pt-4">
      <h3 className="text-base">
        {levers.length === 1 ? "What would close the gap" : "Any one of these would close the gap"}
      </h3>
      <ul className="mt-2 list-disc space-y-1.5 pl-5">
        {levers.map((lever) => (
          <li key={lever.kind}>{leverText(lever)}</li>
        ))}
      </ul>
    </div>
  );
}

function CashPanel({ plan, result }: { plan: Plan; result: Result }) {
  const { mortgage } = result;
  const percent = Math.min(100, Math.floor((plan.saved_cents * 100) / result.cash_needed_cents));
  const isMinimum = mortgage.down_payment_cents === mortgage.minimum_down_cents;
  return (
    <Panel title="Cash you need">
      <ProgressBar thick percent={percent} />
      <p className="mt-2 mb-4 text-sm">
        <span className="figure font-bold">{about(plan.saved_cents)}</span> saved of{" "}
        <span className="figure">{about(result.cash_needed_cents)}</span> ({percent}%)
      </p>
      <dl>
        <Row
          label={isMinimum ? "Smallest down payment allowed" : "Down payment"}
          value={about(mortgage.down_payment_cents)}
        />
        <Row label="Closing costs, on the high side" value={about(result.closing_high_cents)} />
        {mortgage.premium_tax_cents > 0 && (
          <Row label="Sales tax on mortgage insurance" value={about(mortgage.premium_tax_cents)} />
        )}
        <Row label="Total" value={about(result.cash_needed_cents)} strong />
        <Row
          label={result.cash_gap_cents ? "Still to save" : "You have enough"}
          value={about(result.cash_gap_cents)}
        />
      </dl>
      <Levers levers={result.cash_levers} />
    </Panel>
  );
}

function IncomePanel({ plan, result }: { plan: Plan; result: Result }) {
  return (
    <Panel title="Income lenders look for">
      <dl>
        <Row label="Income needed per year" value={about(result.income_needed_cents)} />
        <Row label="Your household income" value={about(plan.gross_income_cents)} />
        <Row
          label={result.income_gap_cents ? "Gap" : "You have enough"}
          value={about(result.income_gap_cents)}
          strong
        />
      </dl>
      <Levers levers={result.income_levers} />
    </Panel>
  );
}

function MonthlyPanel({ plan, result }: { plan: Plan; result: Result }) {
  const { mortgage, costs } = result;
  return (
    <Panel title="What it would cost each month">
      <dl>
        <Row
          label={`Mortgage at ${rate(plan.rate_bps)} over ${mortgage.amortization_years} years`}
          value={about(mortgage.payment_cents)}
        />
        <Row label="Property tax" value={about(costs.property_tax_cents)} />
        <Row label="Heating" value={about(costs.heating_cents)} />
        {costs.condo_fee_cents > 0 && (
          <Row label="Condo fees" value={about(costs.condo_fee_cents)} />
        )}
        <Row label="Total" value={about(mortgage.payment_cents + costs.total_cents)} strong />
      </dl>
      {mortgage.amortization_years < plan.amortization_years && (
        <p className="mt-3 text-sm">
          You picked {plan.amortization_years} years, but a loan with less than 20% down can only
          run that long for a first home or a new build. We used {mortgage.amortization_years}.
        </p>
      )}
    </Panel>
  );
}

function Assumptions({ plan, result }: { plan: Plan; result: Result }) {
  const { mortgage } = result;
  return (
    <Panel title="What we assumed">
      <ul className="list-disc space-y-1.5 pl-5 text-sm">
        <li>
          Your rate stays at {rate(plan.rate_bps)}. Lenders test you at{" "}
          {rate(result.stress_rate_bps)}, so we did too.
        </li>
        {mortgage.is_insured && (
          <li>
            Mortgage insurance of {about(mortgage.premium_cents)} is added to the loan, because the
            down payment is under 20%.
          </li>
        )}
        <li>
          Closing costs run from {about(result.closing_low_cents)} to{" "}
          {about(result.closing_high_cents)}. We planned for the high end. Land transfer tax in some
          cities can cost more.
        </li>
        {plan.property_tax_cents === null && <li>Property tax is 1% of the price per year.</li>}
        {plan.heating_cents === null && <li>Heating costs $150 a month.</li>}
        <li>
          Home prices, your income and your debts stay the same, and savings earn no interest.
        </li>
        <li>GST or HST on a new home, repairs and home insurance are not included.</li>
      </ul>
    </Panel>
  );
}

function headline(plan: Plan, result: Result): string {
  if (result.cash_gap_cents === 0 && result.income_gap_cents === 0) {
    return `A ${about(plan.price_cents)} home looks within reach`;
  }
  if (result.affordable_price_cents < 1_000_000)
    return "Here is what stands between you and a home";
  const thousands = Math.floor(result.affordable_price_cents / 100_000) * 100_000;
  return `Today you could aim for about ${about(thousands)}`;
}

function Limits({ result }: { result: Result }) {
  return (
    <p className="mt-3 max-w-prose text-ink-soft">
      Your savings cover the smallest down payment and closing costs up to{" "}
      <strong className="figure text-ink">{about(result.price_by_savings_cents)}</strong>. Your
      income supports up to{" "}
      <strong className="figure text-ink">{about(result.price_by_income_cents)}</strong>.
    </p>
  );
}

export function House() {
  const { data, error, mutate } = useApi<Schemas["HouseResponse"]>("/house");
  const [editing, setEditing] = useState(false);
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your house plan" />;
  const { plan, result } = data;

  if (!plan || !result || editing) {
    return (
      <div>
        <PageHeader title={editing ? "Change your house plan" : "How far away is a home?"}>
          <p>
            See the cash you need, what your income supports, and what would close the gap. Built on
            Canadian rules.
          </p>
          <LearnLink lesson="first-home">New to this? Read the first home lesson</LearnLink>
        </PageHeader>
        <Panel title="Your numbers">
          <HouseForm plan={plan} close={editing ? () => setEditing(false) : undefined} />
        </Panel>
        <Disclaimer />
      </div>
    );
  }
  return (
    <>
      <div className="mb-8 flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="animate-rise">
          <h1 className="text-4xl sm:text-5xl">{headline(plan, result)}</h1>
          <Limits result={result} />
        </div>
        <Button look="secondary" onClick={() => setEditing(true)}>
          Change my numbers
        </Button>
      </div>
      <div className="mb-6 animate-rise rounded-md bg-tint p-5 sm:p-7">
        <Explanation explanation={result.explanation} round />
        <AiExplanation path="/house/explain" round />
      </div>
      <div className="stagger grid items-start gap-6 lg:grid-cols-2">
        <CashPanel plan={plan} result={result} />
        <IncomePanel plan={plan} result={result} />
        <MonthlyPanel plan={plan} result={result} />
        <Assumptions plan={plan} result={result} />
      </div>
      <HouseRules />
      <LearnLink lesson="mortgages">How mortgages work, in plain words</LearnLink>
      <Disclaimer />
    </>
  );
}
