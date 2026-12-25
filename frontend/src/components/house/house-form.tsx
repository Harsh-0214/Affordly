"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney, parseRate, rate } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { CheckField, MoneyField, SelectField, TextField } from "../ui/field";

type Plan = Schemas["HousePlanFields"];

const PROVINCES: Record<Schemas["Province"], string> = {
  AB: "Alberta",
  BC: "British Columbia",
  MB: "Manitoba",
  NB: "New Brunswick",
  NL: "Newfoundland and Labrador",
  NS: "Nova Scotia",
  NT: "Northwest Territories",
  NU: "Nunavut",
  ON: "Ontario",
  PE: "Prince Edward Island",
  QC: "Quebec",
  SK: "Saskatchewan",
  YT: "Yukon",
};

const YEARS = [15, 20, 25, 30] as const;
const NEEDED = ["price_cents", "saved_cents", "gross_income_cents"] as const;
const ZERO_IF_EMPTY = ["monthly_cents", "debt_cents", "condo_fee_cents"] as const;
const OPTIONAL = ["down_payment_cents", "property_tax_cents", "heating_cents"] as const;

function read(form: FormData): { plan?: Plan; problems: Record<string, string> } {
  const problems: Record<string, string> = {};
  const text = (name: string) => String(form.get(name) ?? "").trim();
  const amount = (name: string): number => {
    const cents = parseMoney(text(name));
    if (cents === null) problems[name] = "Enter an amount such as 1,250 or 1250.50.";
    return cents ?? 0;
  };
  const [price_cents, saved_cents, gross_income_cents] = NEEDED.map(amount);
  const [monthly_cents, debt_cents, condo_fee_cents] = ZERO_IF_EMPTY.map((name) =>
    text(name) ? amount(name) : 0,
  );
  const [down_payment_cents, property_tax_cents, heating_cents] = OPTIONAL.map((name) =>
    text(name) ? amount(name) : null,
  );
  const rate_bps = parseRate(text("rate"));
  if (rate_bps === null || rate_bps > 2500) problems.rate = "Enter a rate such as 4.59.";
  if (!problems.price_cents && (price_cents! < 1_000_000 || price_cents! > 1_000_000_000)) {
    problems.price_cents = "Enter a price from $10,000 to $10,000,000.";
  }
  if (Object.keys(problems).length > 0) return { problems };
  return {
    problems,
    plan: {
      price_cents: price_cents!,
      saved_cents: saved_cents!,
      gross_income_cents: gross_income_cents!,
      monthly_cents: monthly_cents!,
      debt_cents: debt_cents!,
      condo_fee_cents: condo_fee_cents!,
      down_payment_cents,
      property_tax_cents,
      heating_cents,
      rate_bps: rate_bps!,
      province: text("province") as Schemas["Province"],
      amortization_years: Number(text("amortization_years")) as Plan["amortization_years"],
      first_home_or_new: form.has("first_home_or_new"),
    },
  };
}

export function HouseForm({ plan, close }: { plan: Plan | null; close?: () => void }) {
  const { run, busy, error } = useAction();
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [showMore, setShowMore] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = read(new FormData(event.currentTarget));
    setProblems(result.problems);
    if (OPTIONAL.some((name) => result.problems[name]) || result.problems.condo_fee_cents) {
      setShowMore(true);
    }
    if (result.plan && (await run(() => api("/house", "PUT", result.plan)))) close?.();
  }

  const moneyField = (
    name: keyof Plan & string,
    label: string,
    hint?: string,
    required = false,
  ) => (
    <MoneyField
      label={label}
      name={name}
      hint={hint}
      defaultValue={plan ? moneyInputValue(plan[name] as number | null) : ""}
      error={problems[name]}
      required={required}
    />
  );

  return (
    <form onSubmit={submit} className="space-y-6">
      <div className="grid items-end gap-5 sm:grid-cols-2">
        {moneyField("price_cents", "Price of the home", undefined, true)}
        <SelectField label="Where" name="province" defaultValue={plan?.province ?? "ON"}>
          {Object.entries(PROVINCES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        {moneyField("saved_cents", "Saved for it so far", undefined, true)}
        {moneyField("monthly_cents", "Setting aside each month")}
        {moneyField(
          "gross_income_cents",
          "Household income per year",
          "Before tax, for everyone buying.",
          true,
        )}
        {moneyField(
          "debt_cents",
          "Debt payments per month",
          "Car loans, student loans, card minimums.",
        )}
        <TextField
          label="Mortgage rate (%)"
          name="rate"
          inputMode="decimal"
          autoComplete="off"
          hint="Use a quote from a bank or broker. We do not guess rates."
          defaultValue={plan ? rate(plan.rate_bps).replace("%", "") : ""}
          error={problems.rate}
          required
        />
      </div>
      <CheckField
        label="First home, or a newly built home"
        name="first_home_or_new"
        defaultChecked={plan?.first_home_or_new ?? true}
        hint="This decides whether a 30-year loan is allowed with a small down payment."
      />
      <details
        open={showMore}
        onToggle={(event) => setShowMore(event.currentTarget.open)}
        className="border-t border-line pt-3"
      >
        <summary className="min-h-11 content-center font-bold">More details (optional)</summary>
        <div className="mt-3 grid items-end gap-5 sm:grid-cols-2">
          {moneyField(
            "down_payment_cents",
            "Down payment you want to make",
            "Leave empty to use the smallest one allowed.",
          )}
          <SelectField
            label="Years to pay it off"
            name="amortization_years"
            defaultValue={plan?.amortization_years ?? 25}
          >
            {YEARS.map((years) => (
              <option key={years} value={years}>
                {years} years
              </option>
            ))}
          </SelectField>
          {moneyField(
            "property_tax_cents",
            "Property tax per month",
            "Leave empty to use 1% of the price per year.",
          )}
          {moneyField("heating_cents", "Heating per month", "Leave empty to use $150.")}
          {moneyField("condo_fee_cents", "Condo fees per month")}
        </div>
      </details>
      {error && <ErrorNote>{error}</ErrorNote>}
      {Object.keys(problems).length > 0 && (
        <ErrorNote>Some details need fixing. Check the marked fields.</ErrorNote>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          Show my plan
        </Button>
        {close && (
          <Button look="quiet" onClick={close}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  );
}
